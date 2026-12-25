"""Analytics, history querying, and CSV/PDF reporting service."""
from __future__ import annotations

import csv
import io
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session, joinedload

from app.ml.audio_emotion_model import audio_emotion_model
from app.ml.constants import EMOTION_CLASSES
from app.ml.text_emotion_model import text_emotion_model
from app.ml.whisper_asr import whisper_asr
from app.models.entities import AudioFile, EmotionPrediction, Transcription, User
from app.reports.pdf_builder import build_analytics_pdf


def _latest_prediction(tx: Transcription) -> Optional[EmotionPrediction]:
    if not tx.emotion_predictions:
        return None
    return max(tx.emotion_predictions, key=lambda p: p.created_at)


def _to_history_item(tx: Transcription, pred: Optional[EmotionPrediction]) -> Dict[str, Any]:
    audio = tx.audio_file
    return {
        "id": tx.id,
        "audio_id": audio.id,
        "transcription_id": tx.id,
        "prediction_id": pred.id if pred else None,
        "filename": audio.filename,
        "source": audio.source,
        "duration": audio.duration,
        "format": audio.format,
        "transcript": tx.transcript,
        "language": tx.language,
        "audio_emotion": pred.audio_emotion if pred else None,
        "text_emotion": pred.text_emotion if pred else None,
        "hybrid_emotion": pred.hybrid_emotion if pred else None,
        "audio_confidence": pred.audio_confidence if pred else None,
        "text_confidence": pred.text_confidence if pred else None,
        "hybrid_confidence": pred.hybrid_confidence if pred else None,
        "audio_status": pred.audio_status if pred else None,
        "text_status": pred.text_status if pred else None,
        "hybrid_status": pred.hybrid_status if pred else None,
        "processing_time": (pred.processing_time if pred else 0.0) + (tx.processing_time or 0.0),
        "created_at": tx.created_at,
    }


def query_history(
    db: Session,
    user: User,
    search: Optional[str] = None,
    emotion: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    page: int = 1,
    page_size: int = 20,
    scope_all: bool = False,
) -> Tuple[List[Dict[str, Any]], int]:
    q = (
        db.query(Transcription)
        .join(AudioFile, Transcription.audio_id == AudioFile.id)
        .options(
            joinedload(Transcription.audio_file),
            joinedload(Transcription.emotion_predictions),
        )
    )
    if not (scope_all and user.role == "admin"):
        q = q.filter(AudioFile.user_id == user.id)
    if date_from:
        q = q.filter(Transcription.created_at >= date_from)
    if date_to:
        q = q.filter(Transcription.created_at <= date_to)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((Transcription.transcript.ilike(like)) | (AudioFile.filename.ilike(like)))

    rows = q.order_by(Transcription.created_at.desc()).all()

    items: List[Dict[str, Any]] = []
    for tx in rows:
        pred = _latest_prediction(tx)
        item = _to_history_item(tx, pred)
        if emotion and emotion.lower() != "all":
            target = emotion.strip().lower()
            candidates = {
                (item["hybrid_emotion"] or "").lower(),
                (item["text_emotion"] or "").lower(),
                (item["audio_emotion"] or "").lower(),
            }
            if target not in candidates:
                continue
        items.append(item)

    total = len(items)
    start = max(0, (page - 1) * page_size)
    return items[start : start + page_size], total


def get_dashboard_analytics(
    db: Session,
    user: User,
    days: int = 30,
) -> Dict[str, Any]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days) if days > 0 else None

    audio_q = db.query(AudioFile).filter(AudioFile.user_id == user.id)
    if cutoff:
        audio_q = audio_q.filter(AudioFile.created_at >= cutoff)
    total_recordings = audio_q.count()

    tx_q = (
        db.query(Transcription)
        .join(AudioFile, Transcription.audio_id == AudioFile.id)
        .options(joinedload(Transcription.audio_file), joinedload(Transcription.emotion_predictions))
        .filter(AudioFile.user_id == user.id)
    )
    if cutoff:
        tx_q = tx_q.filter(Transcription.created_at >= cutoff)
    transcriptions = tx_q.order_by(Transcription.created_at.desc()).all()

    emo_counter: Counter = Counter()
    confidences: List[float] = []
    weekly_buckets: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"date": "", "count": 0})
    monthly_buckets: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"month": "", "count": 0})
    recent_items: List[Dict[str, Any]] = []

    now = datetime.now(timezone.utc)
    for i in range(6, -1, -1):
        d = (now - timedelta(days=i)).strftime("%Y-%m-%d")
        weekly_buckets[d] = {"date": d, "label": (now - timedelta(days=i)).strftime("%a"), "count": 0}

    for tx in transcriptions:
        pred = _latest_prediction(tx)
        item = _to_history_item(tx, pred)
        if len(recent_items) < 6:
            recent_items.append(item)

        if pred:
            emo = pred.hybrid_emotion or pred.text_emotion or pred.audio_emotion
            if emo:
                emo_counter[emo] += 1
            conf = pred.hybrid_confidence
            if conf is None:
                conf = pred.text_confidence if pred.text_confidence is not None else pred.audio_confidence
            if conf is not None:
                confidences.append(float(conf))

        tx_date = tx.created_at.strftime("%Y-%m-%d")
        if tx_date in weekly_buckets:
            weekly_buckets[tx_date]["count"] += 1

        month_key = tx.created_at.strftime("%Y-%m")
        if month_key not in monthly_buckets:
            monthly_buckets[month_key] = {
                "month": tx.created_at.strftime("%b %Y"),
                "sort_key": month_key,
                "count": 0,
                **{e: 0 for e in EMOTION_CLASSES},
            }
        monthly_buckets[month_key]["count"] += 1
        if pred:
            emo = pred.hybrid_emotion or pred.text_emotion or pred.audio_emotion
            if emo in EMOTION_CLASSES:
                monthly_buckets[month_key][emo] += 1

    emotion_distribution = [
        {"emotion": emo, "count": emo_counter.get(emo, 0)} for emo in EMOTION_CLASSES
    ]
    most_detected = emo_counter.most_common(1)[0][0] if emo_counter else None
    avg_conf = round(sum(confidences) / len(confidences), 4) if confidences else None

    monthly_trends = sorted(monthly_buckets.values(), key=lambda x: x["sort_key"])
    for m in monthly_trends:
        m.pop("sort_key", None)

    return {
        "total_recordings": total_recordings,
        "total_analyzed_sessions": len(transcriptions),
        "most_detected_emotion": most_detected,
        "average_confidence": avg_conf,
        "emotion_distribution": emotion_distribution,
        "weekly_activity": list(weekly_buckets.values()),
        "monthly_trends": monthly_trends,
        "recent_analyses": recent_items,
        "model_status": {
            "whisper": whisper_asr.status_info,
            "text_emotion": text_emotion_model.status_info,
            "audio_emotion": audio_emotion_model.status_info,
        },
    }


def _collect_report_rows(
    db: Session,
    user: User,
    emotion: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    q = (
        db.query(Transcription)
        .join(AudioFile, Transcription.audio_id == AudioFile.id)
        .options(joinedload(Transcription.audio_file), joinedload(Transcription.emotion_predictions))
        .filter(AudioFile.user_id == user.id)
    )
    if date_from:
        q = q.filter(Transcription.created_at >= date_from)
    if date_to:
        q = q.filter(Transcription.created_at <= date_to)
    rows = []
    for tx in q.order_by(Transcription.created_at.desc()).all():
        pred = _latest_prediction(tx)
        audio = tx.audio_file
        if emotion and emotion.lower() != "all":
            target = emotion.lower()
            if not pred or target not in {
                (pred.hybrid_emotion or "").lower(),
                (pred.text_emotion or "").lower(),
                (pred.audio_emotion or "").lower(),
            }:
                continue
        rows.append(
            {
                "analysis_id": pred.id if pred else tx.id,
                "recording_date": tx.created_at.isoformat(),
                "filename": audio.filename,
                "duration": audio.duration,
                "transcript": tx.transcript,
                "language": tx.language or "",
                "audio_emotion": pred.audio_emotion if pred else "",
                "text_emotion": pred.text_emotion if pred else "",
                "hybrid_emotion": pred.hybrid_emotion if pred else "",
                "audio_confidence": pred.audio_confidence if pred else None,
                "text_confidence": pred.text_confidence if pred else None,
                "hybrid_confidence": pred.hybrid_confidence if pred else None,
                "model_info": f"{tx.model_name} | {pred.model_version if pred else 'N/A'}",
                "processing_time": round((tx.processing_time or 0.0) + (pred.processing_time if pred else 0.0), 3),
            }
        )
    return rows


def generate_csv_report(
    db: Session,
    user: User,
    emotion: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> bytes:
    rows = _collect_report_rows(db, user, emotion=emotion, date_from=date_from, date_to=date_to)
    buf = io.StringIO()
    fieldnames = [
        "analysis_id",
        "recording_date",
        "filename",
        "duration",
        "transcript",
        "language",
        "audio_emotion",
        "text_emotion",
        "hybrid_emotion",
        "audio_confidence",
        "text_confidence",
        "hybrid_confidence",
        "model_info",
        "processing_time",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for r in rows:
        writer.writerow(r)
    return buf.getvalue().encode("utf-8")


def generate_pdf_report(
    db: Session,
    user: User,
    emotion: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> bytes:
    rows = _collect_report_rows(db, user, emotion=emotion, date_from=date_from, date_to=date_to)
    scope_parts = []
    if emotion and emotion.lower() != "all":
        scope_parts.append(f"Emotion={emotion}")
    if date_from:
        scope_parts.append(f"From={date_from.strftime('%Y-%m-%d')}")
    if date_to:
        scope_parts.append(f"To={date_to.strftime('%Y-%m-%d')}")
    summary = ", ".join(scope_parts) if scope_parts else "All records"
    return build_analytics_pdf(rows, user_name=user.full_name, user_email=user.email, filter_summary=summary)
