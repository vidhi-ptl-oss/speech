"""Trained Audio Emotion Recognition model loader & inference wrapper.

Never fabricates predictions. If no trained model bundle exists at
AUDIO_EMOTION_MODEL_PATH, returns status='model_not_configured' explicitly while
still returning all real extracted acoustic features.
"""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

import joblib
import numpy as np

from app.core.config import get_settings
from app.ml.audio_features import extract_feature_vector
from app.ml.constants import AUDIO_FEATURE_SCHEMA_VERSION, EMOTION_CLASSES

logger = logging.getLogger(__name__)


def _apply_temperature_scaling(probs: np.ndarray, temperature: float) -> np.ndarray:
    """Apply temperature scaling to a probability vector for calibrated confidence."""
    t = max(0.1, float(temperature))
    eps = 1e-8
    logits = np.log(np.clip(probs, eps, 1.0))
    scaled = logits / t
    scaled = scaled - np.max(scaled)
    exp_s = np.exp(scaled)
    return exp_s / np.sum(exp_s)


class AudioEmotionModelService:
    """Loads a trained sklearn/PyTorch audio emotion bundle from disk."""

    def __init__(self) -> None:
        self._bundle: Optional[Dict[str, Any]] = None
        self._bundle_path: Optional[Path] = None
        self._bundle_mtime: Optional[float] = None
        self._lock = threading.Lock()
        self._load_error: Optional[str] = None

    def _resolve_path(self) -> Path:
        return Path(get_settings().audio_emotion_model_path)

    def load(self, force: bool = False) -> bool:
        path = self._resolve_path()
        if not path.exists():
            with self._lock:
                self._bundle = None
                self._bundle_path = None
                self._bundle_mtime = None
                self._load_error = (
                    f"Trained audio emotion model not found at '{path}'. "
                    "Run scripts/train_audio_model.py on RAVDESS/CREMA-D/TESS/SAVEE to enable audio emotion predictions."
                )
            return False

        mtime = path.stat().st_mtime
        if not force and self._bundle is not None and self._bundle_path == path and self._bundle_mtime == mtime:
            return True

        with self._lock:
            try:
                bundle = joblib.load(path)
                if not isinstance(bundle, dict) or "pipeline" not in bundle or "classes" not in bundle:
                    raise ValueError("Invalid audio model bundle format (missing 'pipeline' or 'classes').")
                if bundle.get("feature_schema_version") != AUDIO_FEATURE_SCHEMA_VERSION:
                    raise ValueError(
                        f"Feature schema mismatch: expected {AUDIO_FEATURE_SCHEMA_VERSION}, "
                        f"got {bundle.get('feature_schema_version')}."
                    )
                self._bundle = bundle
                self._bundle_path = path
                self._bundle_mtime = mtime
                self._load_error = None
                logger.info("Loaded trained audio emotion model from %s", path)
                return True
            except Exception as exc:
                self._bundle = None
                self._load_error = f"Failed to load audio emotion model: {exc}"
                logger.warning(self._load_error)
                return False

    @property
    def is_loaded(self) -> bool:
        return self.load()

    @property
    def status_info(self) -> Dict[str, Any]:
        loaded = self.load()
        if not loaded or self._bundle is None:
            return {
                "id": "audio-emotion-ser",
                "name": "Acoustic Emotion Classifier (SER)",
                "modality": "audio_emotion",
                "status": "model_not_configured",
                "loaded": False,
                "model_version": "unconfigured",
                "metrics": None,
                "notes": self._load_error,
            }
        return {
            "id": "audio-emotion-ser",
            "name": self._bundle.get("model_name", "Acoustic Emotion Classifier"),
            "modality": "audio_emotion",
            "status": "loaded",
            "loaded": True,
            "model_version": self._bundle.get("model_version", "ser-v1.0"),
            "metrics": self._bundle.get("metrics"),
            "notes": (
                f"Trained on {self._bundle.get('dataset', 'unknown')} "
                f"(calibration T={self._bundle.get('temperature', 1.0):.2f})."
            ),
        }

    def predict_from_signal(self, signal: np.ndarray, sr: int = 16000) -> Dict[str, Any]:
        """Extract real acoustic features and predict emotion if a trained model is loaded."""
        t0 = time.perf_counter()
        vec, features = extract_feature_vector(signal, sr)

        if not self.load() or self._bundle is None:
            return {
                "status": "model_not_configured",
                "predicted_emotion": None,
                "confidence": None,
                "probabilities": {},
                "model_name": "Acoustic Emotion Classifier (not configured)",
                "model_version": "unconfigured",
                "processing_time": round(time.perf_counter() - t0, 3),
                "message": self._load_error,
                "acoustic_features": features,
                "metadata": {
                    "feature_schema_version": AUDIO_FEATURE_SCHEMA_VERSION,
                    "feature_vector_dim": int(vec.shape[0]),
                    "training_instructions": (
                        "python scripts/train_audio_model.py --dataset ravdess "
                        "--data-dir datasets/RAVDESS --output trained_models/audio_emotion_bundle.joblib"
                    ),
                },
            }

        pipeline = self._bundle["pipeline"]
        classes = list(self._bundle["classes"])
        temperature = float(self._bundle.get("temperature", 1.0))

        with self._lock:
            raw_probs = pipeline.predict_proba(vec.reshape(1, -1))[0]

        cal_probs = _apply_temperature_scaling(np.asarray(raw_probs, dtype=np.float64), temperature)
        prob_map: Dict[str, float] = {label: 0.0 for label in EMOTION_CLASSES}
        for label, p in zip(classes, cal_probs):
            if label in prob_map:
                prob_map[label] = round(float(p), 5)

        total = sum(prob_map.values())
        if total > 0:
            prob_map = {k: round(v / total, 5) for k, v in prob_map.items()}

        predicted = max(prob_map, key=prob_map.get)
        confidence = prob_map[predicted]
        elapsed = round(time.perf_counter() - t0, 3)

        return {
            "status": "completed",
            "predicted_emotion": predicted,
            "confidence": round(float(confidence), 4),
            "probabilities": prob_map,
            "model_name": self._bundle.get("model_name", "Acoustic Emotion Classifier"),
            "model_version": self._bundle.get("model_version", "ser-v1.0"),
            "processing_time": elapsed,
            "message": None,
            "acoustic_features": features,
            "metadata": {
                "dataset": self._bundle.get("dataset"),
                "temperature": temperature,
                "speaker_independent_split": self._bundle.get("speaker_independent", True),
                "feature_vector_dim": int(vec.shape[0]),
                "validation_f1": (self._bundle.get("metrics") or {}).get("macro_f1"),
            },
        }


audio_emotion_model = AudioEmotionModelService()
