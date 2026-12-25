"""Analysis history list, detail, and delete endpoints."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_client_ip, get_current_user
from app.database.session import get_db
from app.models.entities import AudioFile, Transcription, User
from app.schemas.schemas import HistoryDetailOut, HistoryListResponse
from app.services.analytics_service import _latest_prediction, _to_history_item, query_history
from app.services.audit_service import record_audit
from app.services.audio_service import delete_audio_file_on_disk

router = APIRouter(prefix="/history", tags=["History"])


@router.get("", response_model=HistoryListResponse)
def list_history(
    search: Optional[str] = Query(default=None),
    emotion: Optional[str] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    scope_all: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items, total = query_history(
        db=db,
        user=current_user,
        search=search,
        emotion=emotion,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
        scope_all=scope_all,
    )
    return HistoryListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{item_id}", response_model=HistoryDetailOut)
def get_history_detail(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tx = (
        db.query(Transcription)
        .options(joinedload(Transcription.audio_file), joinedload(Transcription.emotion_predictions))
        .filter(Transcription.id == item_id)
        .first()
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis record not found.")
    if tx.audio_file.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this analysis.")

    pred = _latest_prediction(tx)
    base = _to_history_item(tx, pred)
    return HistoryDetailOut(
        **base,
        probabilities=pred.probability_json if pred else {},
        acoustic_features=pred.acoustic_features_json if pred else {},
        text_analysis=pred.text_analysis_json if pred else {},
        fusion_details=pred.fusion_details_json if pred else {},
        model_name=tx.model_name,
        model_version=pred.model_version if pred else "",
        transcription_confidence=tx.confidence,
        is_edited=tx.is_edited,
        quality_score=tx.audio_file.quality_score,
        quality_label=tx.audio_file.quality_label,
    )


@router.delete("/{item_id}")
def delete_history_item(
    item_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tx = (
        db.query(Transcription)
        .options(joinedload(Transcription.audio_file))
        .filter(Transcription.id == item_id)
        .first()
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis record not found.")
    if tx.audio_file.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this analysis.")

    audio = tx.audio_file
    db.delete(tx)
    db.commit()

    # Remove orphaned audio file if no remaining transcriptions
    remaining = db.query(Transcription).filter(Transcription.audio_id == audio.id).count()
    if remaining == 0:
        delete_audio_file_on_disk(audio)
        db.delete(audio)
        db.commit()

    record_audit(
        db,
        action="HISTORY_DELETED",
        user_id=current_user.id,
        resource_type="transcription",
        resource_id=item_id,
        ip_address=get_client_ip(request),
    )
    return {"message": "Analysis record deleted."}
