"""Audio, text, and hybrid emotion detection REST endpoints."""
from __future__ import annotations

import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.api.transcription import _get_authorized_tx
from app.database.session import get_db
from app.ml.audio_emotion_model import audio_emotion_model
from app.ml.hybrid_fusion import fuse_emotion_predictions
from app.ml.text_emotion_model import text_emotion_model
from app.models.entities import EmotionPrediction, Transcription, User
from app.schemas.schemas import (
    AudioEmotionRequest,
    AudioEmotionResponse,
    EmotionPredictionResult,
    HybridEmotionRequest,
    HybridEmotionResponse,
    TextEmotionRequest,
    TextEmotionResponse,
)
from app.services.audit_service import record_audit
from app.services.audio_service import get_authorized_audio
from app.utils.audio_io import AudioValidationError, load_audio_mono

router = APIRouter(prefix="/emotion", tags=["Emotion Detection"])


def _upsert_prediction(
    db: Session,
    transcription: Optional[Transcription],
    audio_res: Optional[dict] = None,
    text_res: Optional[dict] = None,
    hybrid_res: Optional[dict] = None,
    elapsed: float = 0.0,
) -> Optional[EmotionPrediction]:
    if transcription is None:
        return None
    pred = (
        db.query(EmotionPrediction)
        .filter(EmotionPrediction.transcription_id == transcription.id)
        .order_by(EmotionPrediction.created_at.desc())
        .first()
    )
    if pred is None:
        pred = EmotionPrediction(transcription_id=transcription.id)
        db.add(pred)

    probs = dict(pred.probability_json or {})
    if audio_res is not None:
        pred.audio_emotion = audio_res.get("predicted_emotion")
        pred.audio_confidence = audio_res.get("confidence")
        pred.audio_status = audio_res.get("status", "unavailable")
        probs["audio"] = audio_res.get("probabilities", {})
        if audio_res.get("acoustic_features"):
            pred.acoustic_features_json = audio_res["acoustic_features"]

    if text_res is not None:
        pred.text_emotion = text_res.get("predicted_emotion")
        pred.text_confidence = text_res.get("confidence")
        pred.text_status = text_res.get("status", "unavailable")
        probs["text"] = text_res.get("probabilities", {})
        pred.text_analysis_json = {
            "text_stats": text_res.get("text_stats", {}),
            "emotional_keywords": text_res.get("emotional_keywords", []),
            "metadata": text_res.get("metadata", {}),
            "model_name": text_res.get("model_name", ""),
        }

    if hybrid_res is not None:
        pred.hybrid_emotion = hybrid_res.get("hybrid_emotion")
        pred.hybrid_confidence = hybrid_res.get("hybrid_confidence")
        pred.hybrid_status = hybrid_res.get("status", "unavailable")
        probs["hybrid"] = hybrid_res.get("hybrid_probabilities", {})
        pred.fusion_details_json = {
            "agreement": hybrid_res.get("agreement"),
            "prediction_difference": hybrid_res.get("prediction_difference", {}),
            "fusion_method": hybrid_res.get("fusion_method"),
            "effective_weights": hybrid_res.get("effective_weights", {}),
            "explanation": hybrid_res.get("explanation"),
            "limitations": hybrid_res.get("limitations", []),
        }

    pred.probability_json = probs
    parts = []
    if text_res and text_res.get("model_version"):
        parts.append(str(text_res["model_version"]))
    if audio_res and audio_res.get("model_version"):
        parts.append(f"audio:{audio_res['model_version']}")
    pred.model_version = " | ".join(parts) if parts else pred.model_version
    pred.processing_time = round(float(elapsed or pred.processing_time or 0.0), 3)

    db.commit()
    db.refresh(pred)
    return pred


@router.post("/audio", response_model=AudioEmotionResponse)
def detect_audio_emotion(
    payload: AudioEmotionRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    audio = get_authorized_audio(db, payload.audio_id, current_user)
    tx: Optional[Transcription] = None
    if payload.transcription_id:
        tx = _get_authorized_tx(db, payload.transcription_id, current_user)
    else:
        tx = (
            db.query(Transcription)
            .filter(Transcription.audio_id == audio.id)
            .order_by(Transcription.created_at.desc())
            .first()
        )

    try:
        signal, sr = load_audio_mono(audio.file_path, target_sr=16000)
    except AudioValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    res = audio_emotion_model.predict_from_signal(signal, sr)
    pred = _upsert_prediction(db, tx, audio_res=res, elapsed=res.get("processing_time", 0.0))

    record_audit(
        db,
        action="AUDIO_EMOTION_ANALYZED",
        user_id=current_user.id,
        resource_type="audio_file",
        resource_id=audio.id,
        details=f"status={res.get('status')}, emotion={res.get('predicted_emotion')}",
        ip_address=get_client_ip(request),
    )

    return AudioEmotionResponse(
        audio_id=audio.id,
        transcription_id=tx.id if tx else None,
        prediction_id=pred.id if pred else None,
        status=res["status"],
        predicted_emotion=res.get("predicted_emotion"),
        confidence=res.get("confidence"),
        probabilities=res.get("probabilities", {}),
        model_name=res.get("model_name", ""),
        model_version=res.get("model_version", ""),
        processing_time=res.get("processing_time", 0.0),
        message=res.get("message"),
        metadata=res.get("metadata", {}),
        acoustic_features=res.get("acoustic_features", {}),
    )


@router.post("/text", response_model=TextEmotionResponse)
def detect_text_emotion(
    payload: TextEmotionRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tx: Optional[Transcription] = None
    if payload.transcription_id:
        tx = _get_authorized_tx(db, payload.transcription_id, current_user)

    res = text_emotion_model.predict(
        payload.text,
        language=payload.language,
        english_translation=payload.english_translation,
    )
    pred = _upsert_prediction(db, tx, text_res=res, elapsed=res.get("processing_time", 0.0))

    record_audit(
        db,
        action="TEXT_EMOTION_ANALYZED",
        user_id=current_user.id,
        resource_type="transcription" if tx else "text",
        resource_id=tx.id if tx else None,
        details=f"status={res.get('status')}, emotion={res.get('predicted_emotion')}",
        ip_address=get_client_ip(request),
    )

    return TextEmotionResponse(
        transcription_id=tx.id if tx else None,
        prediction_id=pred.id if pred else None,
        status=res["status"],
        predicted_emotion=res.get("predicted_emotion"),
        confidence=res.get("confidence"),
        probabilities=res.get("probabilities", {}),
        model_name=res.get("model_name", ""),
        model_version=res.get("model_version", ""),
        processing_time=res.get("processing_time", 0.0),
        message=res.get("message"),
        metadata=res.get("metadata", {}),
        text_stats=res.get("text_stats", {}),
        emotional_keywords=res.get("emotional_keywords", []),
    )


@router.post("/hybrid", response_model=HybridEmotionResponse)
def detect_hybrid_emotion(
    payload: HybridEmotionRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    t0 = time.perf_counter()
    tx: Optional[Transcription] = None
    audio_id = payload.audio_id
    text_input = payload.text

    if payload.transcription_id:
        tx = _get_authorized_tx(db, payload.transcription_id, current_user)
        audio_id = audio_id or tx.audio_id
        if text_input is None:
            text_input = tx.transcript

    if not audio_id and not (text_input and text_input.strip()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least one of audio_id, transcription_id, or text.",
        )

    # Audio modality
    if audio_id:
        audio = get_authorized_audio(db, audio_id, current_user)
        try:
            signal, sr = load_audio_mono(audio.file_path, target_sr=16000)
            audio_res = audio_emotion_model.predict_from_signal(signal, sr)
        except Exception as exc:
            audio_res = {
                "status": "error",
                "predicted_emotion": None,
                "confidence": None,
                "probabilities": {},
                "model_name": "Acoustic Emotion Classifier",
                "model_version": "error",
                "processing_time": 0.0,
                "message": f"Audio decoding failed: {exc}",
                "acoustic_features": {},
                "metadata": {},
            }
    else:
        audio_res = {
            "status": "unavailable",
            "predicted_emotion": None,
            "confidence": None,
            "probabilities": {},
            "model_name": "Acoustic Emotion Classifier",
            "model_version": "unprovided",
            "processing_time": 0.0,
            "message": "No audio file was provided for this hybrid request.",
            "acoustic_features": {},
            "metadata": {},
        }

    # Text modality
    lang_hint = payload.language
    if (not lang_hint or lang_hint == "auto") and tx and tx.language:
        lang_hint = tx.language
    text_res = text_emotion_model.predict(
        text_input or "",
        language=lang_hint,
        english_translation=payload.english_translation,
    )

    # Hybrid fusion
    fusion = fuse_emotion_predictions(audio_res, text_res)
    elapsed = round(time.perf_counter() - t0, 3)

    pred = _upsert_prediction(
        db,
        tx,
        audio_res=audio_res,
        text_res=text_res,
        hybrid_res=fusion,
        elapsed=elapsed,
    )

    record_audit(
        db,
        action="HYBRID_EMOTION_ANALYZED",
        user_id=current_user.id,
        resource_type="emotion_prediction" if pred else "hybrid",
        resource_id=pred.id if pred else None,
        details=f"status={fusion['status']}, method={fusion['fusion_method']}, emotion={fusion['hybrid_emotion']}",
        ip_address=get_client_ip(request),
    )

    return HybridEmotionResponse(
        prediction_id=pred.id if pred else None,
        transcription_id=tx.id if tx else None,
        audio_id=audio_id,
        status=fusion["status"],
        hybrid_emotion=fusion["hybrid_emotion"],
        hybrid_confidence=fusion["hybrid_confidence"],
        hybrid_probabilities=fusion["hybrid_probabilities"],
        audio_result=EmotionPredictionResult(
            status=audio_res["status"],
            predicted_emotion=audio_res.get("predicted_emotion"),
            confidence=audio_res.get("confidence"),
            probabilities=audio_res.get("probabilities", {}),
            model_name=audio_res.get("model_name", ""),
            model_version=audio_res.get("model_version", ""),
            processing_time=audio_res.get("processing_time", 0.0),
            message=audio_res.get("message"),
            metadata=audio_res.get("metadata", {}),
        ),
        text_result=EmotionPredictionResult(
            status=text_res["status"],
            predicted_emotion=text_res.get("predicted_emotion"),
            confidence=text_res.get("confidence"),
            probabilities=text_res.get("probabilities", {}),
            model_name=text_res.get("model_name", ""),
            model_version=text_res.get("model_version", ""),
            processing_time=text_res.get("processing_time", 0.0),
            message=text_res.get("message"),
            metadata=text_res.get("metadata", {}),
        ),
        agreement=fusion["agreement"],
        prediction_difference=fusion["prediction_difference"],
        fusion_method=fusion["fusion_method"],
        explanation=fusion["explanation"],
        limitations=fusion["limitations"],
        model_version="hybrid-v1.0",
        processing_time=elapsed,
        acoustic_features=audio_res.get("acoustic_features", {}),
        text_stats=text_res.get("text_stats", {}),
        emotional_keywords=text_res.get("emotional_keywords", []),
    )
