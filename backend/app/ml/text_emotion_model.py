"""Multilingual Text Emotion Detection (English 🇬🇧, Hindi 🇮🇳, Gujarati 🇮🇳).

- English ('en'): Uses real Hugging Face `j-hartmann/emotion-english-distilroberta-base`.
- Hindi ('hi') & Gujarati ('gu'): Uses English transformer translation when provided
  (e.g., from Whisper `task='translate'`), OR our curated Indic + Romanized Python NLP
  emotion lexicon (honestly labeled as `multilingual_lexicon_nlp`).
"""
from __future__ import annotations

import logging
import os
import re
import threading
import time
from typing import Any, Dict, List, Optional

import torch

from app.core.config import get_settings
from app.ml.constants import (
    DISTILROBERTA_LABEL_MAP,
    EMOTION_CLASSES,
    EMOTION_EMOJIS,
    SUPPORTED_LANGUAGES,
)
from app.ml.nlp_multilingual import (
    build_nlp_summary,
    detect_language,
    extract_multilingual_keywords,
    predict_emotion_indic_lexicon,
)

logger = logging.getLogger(__name__)


def normalize_text(text: str) -> str:
    """Clean whitespace and stray control characters while preserving Unicode scripts & emojis."""
    cleaned = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", text or "")
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_text_statistics(text: str, language: str = "en") -> Dict[str, Any]:
    return build_nlp_summary(normalize_text(text), language)


def extract_emotional_keywords(text: str, language: str = "en", max_keywords: int = 12) -> List[Dict[str, Any]]:
    return extract_multilingual_keywords(normalize_text(text), language)[:max_keywords]


class TextEmotionModelService:
    """Thread-safe lazy loader for the Hugging Face emotion transformer + multilingual Python NLP."""

    def __init__(self) -> None:
        self._tokenizer = None
        self._model = None
        self._model_name: Optional[str] = None
        self._device: str = "cpu"
        self._lock = threading.Lock()
        self._load_error: Optional[str] = None

    @property
    def is_loaded(self) -> bool:
        return self._model is not None and self._tokenizer is not None

    @property
    def status_info(self) -> Dict[str, Any]:
        settings = get_settings()
        return {
            "id": "text-emotion-transformer",
            "name": f"{settings.text_emotion_model_name} + HI/GU NLP",
            "modality": "text_emotion",
            "status": "loaded" if self.is_loaded else ("error" if self._load_error else "available_lazy"),
            "loaded": self.is_loaded,
            "model_version": settings.text_emotion_model_name,
            "device": self._device,
            "notes": self._load_error
            or "English uses DistilRoBERTa emotion transformer. Hindi & Gujarati use Whisper English translation + transformer (voice) or multilingual Python NLP lexicon (text).",
        }

    def load(self) -> bool:
        if self.is_loaded:
            return True
        with self._lock:
            if self.is_loaded:
                return True
            settings = get_settings()
            if settings.hf_offline:
                os.environ.setdefault("HF_HUB_OFFLINE", "1")
            try:
                from transformers import AutoModelForSequenceClassification, AutoTokenizer

                model_name = settings.text_emotion_model_name
                device = "cuda" if torch.cuda.is_available() else "cpu"
                logger.info("Loading text emotion model '%s' on %s...", model_name, device)
                try:
                    tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
                    model = AutoModelForSequenceClassification.from_pretrained(
                        model_name, local_files_only=True
                    )
                except Exception:
                    if settings.hf_offline:
                        raise
                    tokenizer = AutoTokenizer.from_pretrained(model_name)
                    model = AutoModelForSequenceClassification.from_pretrained(model_name)

                model.to(device)
                model.eval()
                self._tokenizer = tokenizer
                self._model = model
                self._model_name = model_name
                self._device = device
                self._load_error = None
                return True
            except Exception as exc:
                self._load_error = f"Text emotion transformer unavailable: {exc}"
                logger.warning(self._load_error)
                return False

    def _run_transformer(self, english_text: str) -> Dict[str, Any]:
        with self._lock:
            inputs = self._tokenizer(
                english_text,
                return_tensors="pt",
                truncation=True,
                max_length=512,
                padding=True,
            )
            inputs = {k: v.to(self._device) for k, v in inputs.items()}
            with torch.no_grad():
                logits = self._model(**inputs).logits
                probs_raw = torch.softmax(logits, dim=-1)[0].cpu().tolist()

        id2label = self._model.config.id2label
        raw_probs: Dict[str, float] = {}
        canonical: Dict[str, float] = {label: 0.0 for label in EMOTION_CLASSES}
        for idx, p in enumerate(probs_raw):
            raw_label = str(id2label.get(idx, idx)).lower()
            raw_probs[raw_label] = round(float(p), 5)
            mapped = DISTILROBERTA_LABEL_MAP.get(raw_label)
            if mapped:
                canonical[mapped] += float(p)

        total = sum(canonical.values())
        if total <= 0:
            return {"ok": False, "raw_probs": raw_probs}

        canonical = {k: round(v / total, 5) for k, v in canonical.items()}
        predicted = max(canonical, key=canonical.get)
        return {
            "ok": True,
            "predicted_emotion": predicted,
            "confidence": round(float(canonical[predicted]), 4),
            "probabilities": canonical,
            "raw_probs": raw_probs,
        }

    def predict(
        self,
        text: str,
        language: Optional[str] = None,
        english_translation: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Classify emotion for English, Hindi, or Gujarati text."""
        t0 = time.perf_counter()
        cleaned = normalize_text(text)
        detected_lang = detect_language(cleaned, preferred=None if (not language or language == "auto") else language)
        lang_meta = SUPPORTED_LANGUAGES.get(detected_lang, SUPPORTED_LANGUAGES["en"])
        stats = extract_text_statistics(cleaned, detected_lang)
        keywords = extract_emotional_keywords(cleaned, detected_lang)

        if not cleaned:
            return {
                "status": "unavailable",
                "predicted_emotion": None,
                "confidence": None,
                "probabilities": {},
                "model_name": get_settings().text_emotion_model_name,
                "model_version": "multilingual-v1.0",
                "processing_time": round(time.perf_counter() - t0, 3),
                "message": "No text provided for emotion classification.",
                "text_stats": stats,
                "emotional_keywords": keywords,
                "metadata": {"language": detected_lang, "language_name": lang_meta["name"], "flag": lang_meta["flag"]},
            }

        # Case 1: Hindi/Gujarati WITHOUT English translation -> honest multilingual Python NLP lexicon
        if detected_lang in {"hi", "gu"} and not (english_translation and english_translation.strip()):
            indic = predict_emotion_indic_lexicon(cleaned, detected_lang)
            return {
                "status": "completed",
                "predicted_emotion": indic["predicted_emotion"],
                "confidence": indic["confidence"],
                "probabilities": indic["probabilities"],
                "model_name": indic["model_name"],
                "model_version": indic["model_version"],
                "processing_time": round(time.perf_counter() - t0, 3),
                "message": None,
                "text_stats": stats,
                "emotional_keywords": indic["keywords"],
                "metadata": {
                    "emoji": indic["emoji"],
                    "language": detected_lang,
                    "language_name": lang_meta["name"],
                    "flag": lang_meta["flag"],
                    "method": indic["method"],
                    "note": indic["note"],
                    "task_type": "emotion_classification",
                },
            }

        # Case 2: English (or Hindi/Gujarati translated to English via Whisper) -> Real DistilRoBERTa Transformer
        model_input = english_translation.strip() if (detected_lang in {"hi", "gu"} and english_translation) else cleaned
        if not self.load():
            # Honest fallback to lexicon when transformer isn't available offline
            lex_res = predict_emotion_indic_lexicon(cleaned, detected_lang)
            return {
                "status": "completed",
                "predicted_emotion": lex_res["predicted_emotion"],
                "confidence": lex_res["confidence"],
                "probabilities": lex_res["probabilities"],
                "model_name": lex_res["model_name"],
                "model_version": lex_res["model_version"],
                "processing_time": round(time.perf_counter() - t0, 3),
                "message": f"Transformer unavailable; used {lang_meta['name']} lexicon NLP.",
                "text_stats": stats,
                "emotional_keywords": lex_res["keywords"],
                "metadata": {
                    "emoji": lex_res["emoji"],
                    "language": detected_lang,
                    "language_name": lang_meta["name"],
                    "flag": lang_meta["flag"],
                    "method": "multilingual_lexicon_fallback",
                },
            }

        tr = self._run_transformer(model_input)
        if not tr.get("ok"):
            return {
                "status": "error",
                "predicted_emotion": None,
                "confidence": None,
                "probabilities": {},
                "model_name": self._model_name or "",
                "model_version": "transformer-v1.0",
                "processing_time": round(time.perf_counter() - t0, 3),
                "message": "Transformer returned unmappable emotion labels.",
                "text_stats": stats,
                "emotional_keywords": keywords,
                "metadata": {"raw_model_probabilities": tr.get("raw_probs", {})},
            }

        predicted = tr["predicted_emotion"]
        method = "whisper_translated_transformer" if detected_lang in {"hi", "gu"} else "distilroberta_transformer"
        return {
            "status": "completed",
            "predicted_emotion": predicted,
            "confidence": tr["confidence"],
            "probabilities": tr["probabilities"],
            "model_name": self._model_name or get_settings().text_emotion_model_name,
            "model_version": "distilroberta-emotion-v1",
            "processing_time": round(time.perf_counter() - t0, 3),
            "message": None,
            "text_stats": stats,
            "emotional_keywords": keywords,
            "metadata": {
                "emoji": EMOTION_EMOJIS.get(predicted, "😐"),
                "language": detected_lang,
                "language_name": lang_meta["name"],
                "flag": lang_meta["flag"],
                "method": method,
                "english_translation": model_input if detected_lang in {"hi", "gu"} else None,
                "raw_model_probabilities": tr["raw_probs"],
                "task_type": "emotion_classification",
            },
        }


text_emotion_model = TextEmotionModelService()
