"""Simple multilingual Python NLP API endpoint (English 🇬🇧, Hindi 🇮🇳, Gujarati 🇮🇳)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.ml.constants import EMOTION_CLASSES, EMOTION_EMOJIS, SUPPORTED_LANGUAGES
from app.ml.text_emotion_model import text_emotion_model
from app.models.entities import User

router = APIRouter(prefix="/nlp", tags=["Multilingual NLP"])


class NLPAnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=20000)
    language: Optional[str] = Field(default="auto", description="auto | en | hi | gu")


@router.get("/languages")
def list_languages():
    """Return supported languages with native names & flags."""
    return {
        "languages": list(SUPPORTED_LANGUAGES.values()),
        "emotions": [{"label": e, "emoji": EMOTION_EMOJIS[e]} for e in EMOTION_CLASSES],
    }


@router.post("/analyze")
def analyze_multilingual_text(
    payload: NLPAnalyzeRequest,
    _user: User = Depends(get_current_user),
):
    """Run full multilingual Python NLP + emotion detection on English, Hindi, or Gujarati text."""
    res = text_emotion_model.predict(payload.text, language=payload.language)
    meta = res.get("metadata") or {}
    predicted = res.get("predicted_emotion")
    probs = res.get("probabilities") or {}
    return {
        "status": res["status"],
        "predicted_emotion": predicted,
        "emoji": EMOTION_EMOJIS.get(predicted or "", "😐"),
        "confidence": res.get("confidence"),
        "language": meta.get("language", "en"),
        "language_name": meta.get("language_name", "English"),
        "flag": meta.get("flag", "🌐"),
        "method": meta.get("method", "unknown"),
        "model_name": res.get("model_name"),
        "processing_time": res.get("processing_time"),
        "probabilities": [
            {
                "emotion": emo,
                "emoji": EMOTION_EMOJIS[emo],
                "score": probs.get(emo, 0.0),
            }
            for emo in EMOTION_CLASSES
        ],
        "emotional_keywords": res.get("emotional_keywords", []),
        "nlp_stats": res.get("text_stats", {}),
        "note": meta.get("note"),
    }
