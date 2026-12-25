"""Audio upload, live recording upload, metadata, and streaming endpoints."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.database.session import get_db
from app.models.entities import User
from app.schemas.schemas import AudioFileOut
from app.services.audit_service import record_audit
from app.services.audio_service import (
    delete_audio_file_on_disk,
    get_authorized_audio,
    save_audio_upload,
)

router = APIRouter(prefix="/audio", tags=["Audio"])


@router.post("/upload", response_model=AudioFileOut, status_code=status.HTTP_201_CREATED)
async def upload_audio(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await save_audio_upload(
        db=db,
        user=current_user,
        upload=file,
        source="upload",
        ip_address=get_client_ip(request),
    )


@router.post("/recording", response_model=AudioFileOut, status_code=status.HTTP_201_CREATED)
async def save_recording(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await save_audio_upload(
        db=db,
        user=current_user,
        upload=file,
        source="recording",
        ip_address=get_client_ip(request),
    )


@router.get("/{audio_id}", response_model=AudioFileOut)
def get_audio(
    audio_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_authorized_audio(db, audio_id, current_user)


@router.get("/{audio_id}/stream")
def stream_audio(
    audio_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    audio = get_authorized_audio(db, audio_id, current_user)
    path = Path(audio.file_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio file missing from storage.")
    media_map = {
        "wav": "audio/wav",
        "mp3": "audio/mpeg",
        "m4a": "audio/mp4",
        "webm": "audio/webm",
        "ogg": "audio/ogg",
    }
    return FileResponse(
        path=str(path),
        media_type=media_map.get(audio.format.lower(), "application/octet-stream"),
        filename=audio.filename,
    )


@router.delete("/{audio_id}")
def delete_audio(
    audio_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    audio = get_authorized_audio(db, audio_id, current_user)
    delete_audio_file_on_disk(audio)
    db.delete(audio)
    db.commit()
    record_audit(
        db,
        action="AUDIO_DELETED",
        user_id=current_user.id,
        resource_type="audio_file",
        resource_id=audio_id,
        ip_address=get_client_ip(request),
    )
    return {"message": "Audio file deleted."}
