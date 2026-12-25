"""OpenAI Whisper speech-to-text inference wrapper."""
from __future__ import annotations

import logging
import math
import threading
import time
from typing import Any, Dict, Optional

import numpy as np

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class WhisperASRService:
    """Lazy-loaded thread-safe OpenAI Whisper ASR engine."""

    def __init__(self) -> None:
        self._model = None
        self._model_name: Optional[str] = None
        self._device: str = "cpu"
        self._lock = threading.Lock()
        self._load_error: Optional[str] = None

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def status_info(self) -> Dict[str, Any]:
        settings = get_settings()
        return {
            "id": "whisper-asr",
            "name": f"OpenAI Whisper ({settings.whisper_model_name})",
            "modality": "speech_to_text",
            "status": "loaded" if self._model is not None else ("error" if self._load_error else "available_lazy"),
            "loaded": self._model is not None,
            "model_version": settings.whisper_model_name,
            "device": self._device,
            "notes": self._load_error or "Loaded on first transcription request for fast startup.",
        }

    def load(self) -> bool:
        if self._model is not None:
            return True
        with self._lock:
            if self._model is not None:
                return True
            settings = get_settings()
            try:
                import torch
                import whisper  # type: ignore

                device = settings.whisper_device
                if device == "auto":
                    device = "cuda" if torch.cuda.is_available() else "cpu"
                logger.info("Loading Whisper model '%s' on %s...", settings.whisper_model_name, device)
                self._model = whisper.load_model(settings.whisper_model_name, device=device)
                self._model_name = settings.whisper_model_name
                self._device = device
                self._load_error = None
                return True
            except Exception as exc:
                self._load_error = f"Whisper model unavailable: {exc}"
                logger.warning(self._load_error)
                return False

    def transcribe(
        self,
        audio_signal: np.ndarray,
        sample_rate: int = 16000,
        language: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Transcribe a mono 16kHz float32 waveform using OpenAI Whisper."""
        t0 = time.perf_counter()
        if audio_signal.size == 0:
            return {
                "status": "error",
                "transcript": "",
                "language": None,
                "confidence": None,
                "model_name": "whisper",
                "processing_time": 0.0,
                "message": "Audio signal is empty.",
            }

        rms = float(np.sqrt(np.mean(audio_signal ** 2) + 1e-12))
        if rms < 1e-4:
            return {
                "status": "completed",
                "transcript": "",
                "language": language or "unknown",
                "confidence": 0.0,
                "model_name": f"whisper-{get_settings().whisper_model_name}",
                "processing_time": round(time.perf_counter() - t0, 3),
                "message": "Audio appears silent; no speech detected.",
            }

        if not self.load():
            return {
                "status": "unavailable",
                "transcript": "",
                "language": None,
                "confidence": None,
                "model_name": f"whisper-{get_settings().whisper_model_name}",
                "processing_time": round(time.perf_counter() - t0, 3),
                "message": self._load_error or "Whisper ASR model is not available.",
            }

        # Ensure float32 mono 16kHz
        waveform = audio_signal.astype(np.float32)
        if sample_rate != 16000 and sample_rate > 0:
            target_len = max(1, int(round(waveform.size * 16000.0 / sample_rate)))
            x_old = np.linspace(0.0, 1.0, num=waveform.size, endpoint=False)
            x_new = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
            waveform = np.interp(x_new, x_old, waveform).astype(np.float32)

        options: Dict[str, Any] = {
            "fp16": self._device == "cuda",
            "verbose": False,
        }
        if language and language.lower() != "auto":
            options["language"] = language.lower()

        with self._lock:
            result = self._model.transcribe(waveform, **options)

        transcript = (result.get("text") or "").strip()
        detected_lang = result.get("language") or language or "unknown"
        segments = result.get("segments") or []

        # For non-English speech (Hindi 'hi', Gujarati 'gu', etc.), also generate an
        # English translation via Whisper so the English emotion transformer can score it!
        english_translation: Optional[str] = None
        if transcript and detected_lang not in {"en", "english", "unknown"}:
            try:
                with self._lock:
                    tr_res = self._model.transcribe(
                        waveform,
                        task="translate",
                        fp16=(self._device == "cuda"),
                        verbose=False,
                    )
                english_translation = (tr_res.get("text") or "").strip() or None
            except Exception as exc:
                logger.warning("Whisper translate failed for %s: %s", detected_lang, exc)

        # Whisper does not output a direct calibrated word accuracy score;
        # we derive an interpretable confidence proxy from exp(mean avg_logprob)
        # adjusted by no_speech_prob, clearly documented in the UI/API.
        confidence: Optional[float] = None
        if segments:
            avg_logprobs = [float(s.get("avg_logprob", -1.0)) for s in segments]
            no_speech = [float(s.get("no_speech_prob", 0.0)) for s in segments]
            mean_lp = sum(avg_logprobs) / len(avg_logprobs)
            mean_ns = sum(no_speech) / len(no_speech)
            raw_conf = math.exp(max(-5.0, min(0.0, mean_lp))) * (1.0 - min(0.95, mean_ns))
            confidence = round(max(0.0, min(1.0, raw_conf)), 4)

        elapsed = round(time.perf_counter() - t0, 3)
        return {
            "status": "completed",
            "transcript": transcript,
            "english_translation": english_translation,
            "language": detected_lang,
            "confidence": confidence,
            "model_name": f"whisper-{self._model_name}",
            "processing_time": elapsed,
            "message": None if transcript else "No intelligible speech detected in the recording.",
        }


whisper_asr = WhisperASRService()
