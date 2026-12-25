"""Validated Hybrid Audio + Text Emotion Fusion.

Uses entropy-based reliability weighting combined with prior modality weights
(rather than naive unweighted averaging). Clearly flags single-modality fallback
when either model is unavailable or unreliable.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from app.core.config import get_settings
from app.ml.constants import EMOTION_CLASSES


def _normalized_entropy_reliability(probs: Dict[str, float]) -> float:
    """Return reliability in [0, 1]: 1.0 = sharp/certain, 0.0 = uniform/uncertain."""
    k = len(EMOTION_CLASSES)
    eps = 1e-12
    h = 0.0
    for c in EMOTION_CLASSES:
        p = max(eps, float(probs.get(c, 0.0)))
        h -= p * math.log(p)
    max_h = math.log(k)
    return max(0.0, min(1.0, 1.0 - (h / max_h)))


def _normalize_probs(probs: Dict[str, float]) -> Dict[str, float]:
    vals = {c: max(0.0, float(probs.get(c, 0.0))) for c in EMOTION_CLASSES}
    s = sum(vals.values())
    if s <= 0:
        return {}
    return {c: vals[c] / s for c in EMOTION_CLASSES}


def fuse_emotion_predictions(
    audio_result: Dict[str, Any],
    text_result: Dict[str, Any],
) -> Dict[str, Any]:
    """Combine calibrated audio and text emotion distributions transparently."""
    settings = get_settings()
    audio_ok = audio_result.get("status") == "completed" and bool(audio_result.get("probabilities"))
    text_ok = text_result.get("status") == "completed" and bool(text_result.get("probabilities"))

    limitations: List[str] = []

    if not audio_ok and not text_ok:
        if audio_result.get("status") == "model_not_configured" or text_result.get("status") == "model_not_configured":
            status = "model_not_configured"
        else:
            status = "unavailable"
        return {
            "status": status,
            "hybrid_emotion": None,
            "hybrid_confidence": None,
            "hybrid_probabilities": {},
            "agreement": None,
            "prediction_difference": {},
            "fusion_method": "none_available",
            "effective_weights": {"audio": 0.0, "text": 0.0},
            "explanation": "Neither audio nor text emotion models produced a valid prediction.",
            "limitations": [
                m
                for m in (
                    f"Audio modality: {audio_result.get('message') or audio_result.get('status')}",
                    f"Text modality: {text_result.get('message') or text_result.get('status')}",
                )
            ],
        }

    # Single-modality honest fallback: never pretend it's a true dual-modality fusion
    if text_ok and not audio_ok:
        t_probs = _normalize_probs(text_result["probabilities"])
        pred = max(t_probs, key=t_probs.get)
        conf = t_probs[pred]
        reason = audio_result.get("message") or audio_result.get("status") or "unavailable"
        limitations.append(
            f"Audio emotion modality unavailable ({reason}); output relies strictly on text emotion classification."
        )
        limitations.append(
            "Vocal prosody, tone, sarcasm, and pitch cues are NOT captured in a text-only fallback."
        )
        return {
            "status": "partial",
            "hybrid_emotion": pred,
            "hybrid_confidence": round(conf, 4),
            "hybrid_probabilities": {k: round(v, 5) for k, v in t_probs.items()},
            "agreement": None,
            "prediction_difference": {},
            "fusion_method": "text_only_fallback",
            "effective_weights": {"audio": 0.0, "text": 1.0},
            "explanation": (
                f"Hybrid fusion fell back to the text transformer ({pred}, {conf*100:.1f}%) "
                "because the acoustic emotion model is not currently configured or available."
            ),
            "limitations": limitations,
        }

    if audio_ok and not text_ok:
        a_probs = _normalize_probs(audio_result["probabilities"])
        pred = max(a_probs, key=a_probs.get)
        conf = a_probs[pred]
        reason = text_result.get("message") or text_result.get("status") or "unavailable"
        limitations.append(
            f"Text emotion modality unavailable ({reason}); output relies strictly on acoustic emotion classification."
        )
        limitations.append(
            "Semantic content and lexical context are NOT captured in an audio-only fallback."
        )
        return {
            "status": "partial",
            "hybrid_emotion": pred,
            "hybrid_confidence": round(conf, 4),
            "hybrid_probabilities": {k: round(v, 5) for k, v in a_probs.items()},
            "agreement": None,
            "prediction_difference": {},
            "fusion_method": "audio_only_fallback",
            "effective_weights": {"audio": 1.0, "text": 0.0},
            "explanation": (
                f"Hybrid fusion fell back to the acoustic SER model ({pred}, {conf*100:.1f}%) "
                "because the transcript/text emotion model was unavailable."
            ),
            "limitations": limitations,
        }

    # Both modalities available -> reliability-weighted calibrated probability fusion
    a_probs = _normalize_probs(audio_result["probabilities"])
    t_probs = _normalize_probs(text_result["probabilities"])

    a_rel = _normalized_entropy_reliability(a_probs)
    t_rel = _normalized_entropy_reliability(t_probs)

    a_conf = float(audio_result.get("confidence") or max(a_probs.values()))
    t_conf = float(text_result.get("confidence") or max(t_probs.values()))

    min_conf = settings.hybrid_min_confidence
    if a_conf < min_conf:
        limitations.append(f"Audio prediction confidence ({a_conf*100:.1f}%) is below reliability threshold ({min_conf*100:.0f}%).")
    if t_conf < min_conf:
        limitations.append(f"Text prediction confidence ({t_conf*100:.1f}%) is below reliability threshold ({min_conf*100:.0f}%).")

    raw_wa = settings.hybrid_audio_weight * (0.25 + 0.75 * a_rel)
    raw_wt = settings.hybrid_text_weight * (0.25 + 0.75 * t_rel)
    # Optionally weight further by validation macro-F1 if provided in audio model metadata
    val_f1 = (audio_result.get("metadata") or {}).get("validation_f1")
    if isinstance(val_f1, (int, float)) and 0.0 < val_f1 <= 1.0:
        raw_wa *= max(0.3, float(val_f1))

    norm = raw_wa + raw_wt
    w_audio = raw_wa / norm
    w_text = raw_wt / norm

    # Log-linear opinion pool (geometric mean in probability space, smoothed)
    eps = 1e-6
    fused_log = {}
    for c in EMOTION_CLASSES:
        pa = max(eps, a_probs[c])
        pt = max(eps, t_probs[c])
        fused_log[c] = math.exp(w_audio * math.log(pa) + w_text * math.log(pt))
    fused_norm = _normalize_probs(fused_log)

    hybrid_emotion = max(fused_norm, key=fused_norm.get)
    hybrid_conf = fused_norm[hybrid_emotion]

    audio_pred = audio_result.get("predicted_emotion")
    text_pred = text_result.get("predicted_emotion")
    agreement = audio_pred == text_pred

    diff = {c: round(a_probs[c] - t_probs[c], 5) for c in EMOTION_CLASSES}

    if agreement:
        explanation = (
            f"Both acoustic and text models agree on '{hybrid_emotion}'. "
            f"Reliability-weighted log-opinion fusion (audio {w_audio*100:.0f}%, text {w_text*100:.0f}%) "
            f"yields {hybrid_conf*100:.1f}% combined confidence."
        )
    else:
        explanation = (
            f"Modality disagreement: audio detected '{audio_pred}' ({a_conf*100:.1f}%) while "
            f"text detected '{text_pred}' ({t_conf*100:.1f}%). Using entropy-based reliability weighting "
            f"(audio {w_audio*100:.0f}%, text {w_text*100:.0f}%), the fused prediction is "
            f"'{hybrid_emotion}' ({hybrid_conf*100:.1f}%). Disagreement can occur with sarcasm, "
            "restrained tone, background noise, or ASR errors."
        )
        limitations.append("Audio and text predictions disagree — review both modality breakdowns.")

    limitations.append(
        "Cross-modal calibration assumes audio and text classifiers are independently calibrated on comparable emotion taxonomies."
    )

    return {
        "status": "completed",
        "hybrid_emotion": hybrid_emotion,
        "hybrid_confidence": round(hybrid_conf, 4),
        "hybrid_probabilities": {k: round(v, 5) for k, v in fused_norm.items()},
        "agreement": agreement,
        "prediction_difference": diff,
        "fusion_method": "reliability_weighted_log_opinion_pool",
        "effective_weights": {
            "audio": round(w_audio, 4),
            "text": round(w_text, 4),
            "audio_entropy_reliability": round(a_rel, 4),
            "text_entropy_reliability": round(t_rel, 4),
        },
        "explanation": explanation,
        "limitations": limitations,
    }
