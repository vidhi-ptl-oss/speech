"""Speech-to-text transcription endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.database.session import get_db
from app.ml.whisper_asr import whisper_asr
from app.models.entities import AudioFile, Transcription, User
from app.schemas.schemas import (
    TranscriptionAnalyzeRequest,
    TranscriptionOut,
    TranscriptionUpdateRequest,
)
from app.services.audit_service import record_audit
from app.services.audio_service import get_authorized_audio
from app.utils.audio_io import AudioValidationError, load_audio_mono

router = APIRouter(prefix="/transcription", tags=["Transcription"])


def _get_authorized_tx(db: Session, tx_id: str, user: User) -> Transcription:
    tx = db.query(Transcription).filter(Transcription.id == tx_id).first()
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transcription not found.")
    audio = db.query(AudioFile).filter(AudioFile.id == tx.audio_id).first()
    if not audio or (audio.user_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this transcription.")
    return tx


@router.post("/analyze", response_model=TranscriptionOut, status_code=status.HTTP_201_CREATED)
def analyze_transcription(
    payload: TranscriptionAnalyzeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    audio = get_authorized_audio(db, payload.audio_id, current_user)
    try:
        signal, sr = load_audio_mono(audio.file_path, target_sr=16000)
    except AudioValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    res = whisper_asr.transcribe(signal, sample_rate=sr, language=payload.language)

    tx = Transcription(
        audio_id=audio.id,
        transcript=res.get("transcript", ""),
        language=res.get("language"),
        confidence=res.get("confidence"),
        model_name=res.get("model_name", "whisper"),
        processing_time=float(res.get("processing_time", 0.0)),
        is_edited=False,
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)

    record_audit(
        db,
        action="TRANSCRIPTION_CREATED",
        user_id=current_user.id,
        resource_type="transcription",
        resource_id=tx.id,
        details=f"audio={audio.id}, lang={tx.language}, status={res.get('status')}",
        ip_address=get_client_ip(request),
    )

    out = TranscriptionOut.model_validate(tx)
    out.status = res.get("status", "completed")
    out.message = res.get("message")
    out.english_translation = res.get("english_translation")
    return out


@router.get("/{transcription_id}", response_model=TranscriptionOut)
def get_transcription(
    transcription_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tx = _get_authorized_tx(db, transcription_id, current_user)
    return TranscriptionOut.model_validate(tx)


@router.put("/{transcription_id}", response_model=TranscriptionOut)
def update_transcription(
    transcription_id: str,
    payload: TranscriptionUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tx = _get_authorized_tx(db, transcription_id, current_user)
    tx.transcript = payload.transcript.strip()
    tx.is_edited = True
    db.commit()
    db.refresh(tx)
    record_audit(
        db,
        action="TRANSCRIPTION_EDITED",
        user_id=current_user.id,
        resource_type="transcription",
        resource_id=tx.id,
        ip_address=get_client_ip(request),
    )
    return TranscriptionOut.model_validate(tx)
