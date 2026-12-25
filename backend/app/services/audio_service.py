"""Audio file ingestion, validation, persistence, and safe retrieval service."""
from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import AudioFile, User
from app.services.audit_service import record_audit
from app.utils.audio_io import (
    AudioValidationError,
    assess_audio_quality,
    load_audio_mono,
    validate_audio_magic_bytes,
)

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _sanitize_filename(filename: str) -> str:
    base = Path(filename or "recording.wav").name
    cleaned = _SAFE_NAME_RE.sub("_", base).strip("._")
    return cleaned[:120] or "audio.wav"


async def save_audio_upload(
    db: Session,
    user: User,
    upload: UploadFile,
    source: str = "upload",
    ip_address: Optional[str] = None,
) -> AudioFile:
    settings = get_settings()
    safe_name = _sanitize_filename(upload.filename or "audio.wav")
    ext = Path(safe_name).suffix.lower().lstrip(".")
    if not ext:
        # Infer from content-type for browser MediaRecorder blobs
        ct = (upload.content_type or "").lower()
        if "webm" in ct:
            ext = "webm"
        elif "ogg" in ct:
            ext = "ogg"
        elif "mp4" in ct or "m4a" in ct:
            ext = "m4a"
        elif "mpeg" in ct or "mp3" in ct:
            ext = "mp3"
        else:
            ext = "wav"
        safe_name = f"{safe_name}.{ext}"

    if ext not in settings.allowed_extensions_set:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format '.{ext}'. Allowed: {', '.join(sorted(settings.allowed_extensions_set))}.",
        )

    raw = await upload.read()
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded audio file is empty.",
        )
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
        )

    try:
        validate_audio_magic_bytes(raw, ext)
    except AudioValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    user_dir = settings.upload_path / user.id
    user_dir.mkdir(parents=True, exist_ok=True)
    audio_id = str(uuid.uuid4())
    dest = user_dir / f"{audio_id}.{ext}"
    dest.write_bytes(raw)

    try:
        signal, sr = load_audio_mono(dest)
        quality = assess_audio_quality(signal, sr)
    except AudioValidationError as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not decode audio file: {exc}",
        ) from exc

    record = AudioFile(
        id=audio_id,
        user_id=user.id,
        filename=safe_name,
        file_path=str(dest.resolve()),
        source=source,
        duration=float(quality["duration"]),
        file_size=len(raw),
        format=ext,
        sample_rate=int(quality["sample_rate"]),
        quality_score=float(quality["quality_score"]),
        quality_label=str(quality["quality_label"]),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    record_audit(
        db,
        action="AUDIO_RECORDED" if source == "recording" else "AUDIO_UPLOADED",
        user_id=user.id,
        resource_type="audio_file",
        resource_id=record.id,
        details=f"{safe_name} ({record.duration:.2f}s, {record.file_size} bytes)",
        ip_address=ip_address,
    )
    return record


def get_authorized_audio(db: Session, audio_id: str, user: User) -> AudioFile:
    audio = db.query(AudioFile).filter(AudioFile.id == audio_id).first()
    if not audio:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio file not found.")
    if audio.user_id != user.id and user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this audio file.")
    return audio


def delete_audio_file_on_disk(audio: AudioFile) -> None:
    try:
        p = Path(audio.file_path)
        if p.exists():
            p.unlink(missing_ok=True)
    except OSError:
        pass
