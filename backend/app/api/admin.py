"""Admin-only management, metrics, model monitoring, and audit endpoints."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_admin
from app.core.config import PROJECT_ROOT
from app.database.session import get_db
from app.ml.audio_emotion_model import audio_emotion_model
from app.ml.constants import SUPPORTED_DATASETS
from app.ml.text_emotion_model import text_emotion_model
from app.ml.whisper_asr import whisper_asr
from app.models.entities import AudioFile, AuditLog, EmotionPrediction, Transcription, User
from app.schemas.schemas import AdminMetricsOut, AdminUserRoleUpdate, ModelInfoOut, UserOut
from app.services.audit_service import record_audit

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/users", response_model=List[UserOut])
def list_users(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return db.query(User).order_by(User.created_at.desc()).all()


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user_role(
    user_id: str,
    payload: AdminUserRoleUpdate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == admin.id and payload.is_active is False:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot deactivate your own admin account.")
    user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    record_audit(
        db,
        action="ADMIN_USER_UPDATED",
        user_id=admin.id,
        resource_type="user",
        resource_id=user.id,
        details=f"role={user.role}, is_active={user.is_active}",
        ip_address=get_client_ip(request),
    )
    return user


@router.get("/metrics", response_model=AdminMetricsOut)
def system_metrics(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    total_users = db.query(User).count()
    active_users = db.query(User).filter(User.is_active.is_(True)).count()
    admin_users = db.query(User).filter(User.role == "admin").count()
    total_audio = db.query(AudioFile).count()
    total_tx = db.query(Transcription).count()
    total_preds = db.query(EmotionPrediction).count()
    storage_bytes = db.query(func.coalesce(func.sum(AudioFile.file_size), 0)).scalar() or 0

    preds = db.query(EmotionPrediction).all()
    emo_counter: Counter = Counter()
    for p in preds:
        emo = p.hybrid_emotion or p.text_emotion or p.audio_emotion
        if emo:
            emo_counter[emo] += 1

    logs = (
        db.query(AuditLog)
        .order_by(AuditLog.timestamp.desc())
        .limit(50)
        .all()
    )
    audit_list = [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "details": l.details,
            "ip_address": l.ip_address,
            "timestamp": l.timestamp.isoformat(),
        }
        for l in logs
    ]

    datasets_info = []
    for ds in SUPPORTED_DATASETS:
        ds_path = PROJECT_ROOT / ds["directory"]
        wav_count = sum(1 for _ in ds_path.rglob("*.wav")) if ds_path.exists() else 0
        datasets_info.append(
            {
                **ds,
                "present": ds_path.exists() and wav_count > 0,
                "wav_count": wav_count,
            }
        )

    return AdminMetricsOut(
        total_users=total_users,
        active_users=active_users,
        admin_users=admin_users,
        total_audio_files=total_audio,
        total_transcriptions=total_tx,
        total_predictions=total_preds,
        total_storage_bytes=int(storage_bytes),
        emotion_breakdown=dict(emo_counter),
        recent_audit_logs=audit_list,
        supported_datasets=datasets_info,
    )


@router.get("/models", response_model=List[ModelInfoOut])
def model_status(_admin: User = Depends(require_admin)):
    return [
        ModelInfoOut(**whisper_asr.status_info),
        ModelInfoOut(**text_emotion_model.status_info),
        ModelInfoOut(**audio_emotion_model.status_info),
    ]
