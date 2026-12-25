"""Canonical emotion labels and shared ML constants."""
from __future__ import annotations

from typing import Dict, List

EMOTION_CLASSES: List[str] = [
    "Happy",
    "Sad",
    "Angry",
    "Neutral",
    "Fear",
    "Surprise",
]

EMOTION_EMOJIS: Dict[str, str] = {
    "Happy": "😊",
    "Sad": "😢",
    "Angry": "😠",
    "Neutral": "😐",
    "Fear": "😨",
    "Surprise": "😲",
}

SUPPORTED_LANGUAGES: Dict[str, Dict[str, str]] = {
    "auto": {"code": "auto", "name": "Auto Detect", "native": "Auto", "flag": "🌐"},
    "en": {"code": "en", "name": "English", "native": "English", "flag": "🇬🇧"},
    "hi": {"code": "hi", "name": "Hindi", "native": "हिन्दी", "flag": "🇮🇳"},
    "gu": {"code": "gu", "name": "Gujarati", "native": "ગુજરાતી", "flag": "🇮🇳"},
}

EMOTION_INDEX: Dict[str, int] = {label: i for i, label in enumerate(EMOTION_CLASSES)}

# Mapping from Hugging Face j-hartmann/emotion-english-distilroberta-base labels
DISTILROBERTA_LABEL_MAP: Dict[str, str] = {
    "joy": "Happy",
    "happy": "Happy",
    "sadness": "Sad",
    "sad": "Sad",
    "anger": "Angry",
    "angry": "Angry",
    "neutral": "Neutral",
    "fear": "Fear",
    "surprise": "Surprise",
}

# Dataset label mappings for RAVDESS, CREMA-D, TESS, SAVEE
RAVDESS_EMOTION_MAP: Dict[str, str] = {
    "01": "Neutral",
    "02": "Neutral",  # calm -> Neutral (documented)
    "03": "Happy",
    "04": "Sad",
    "05": "Angry",
    "06": "Fear",
    "08": "Surprise",
    # "07" = disgust (excluded for 6-class task)
}

CREMAD_EMOTION_MAP: Dict[str, str] = {
    "NEU": "Neutral",
    "HAP": "Happy",
    "SAD": "Sad",
    "ANG": "Angry",
    "FEA": "Fear",
    # "DIS" = disgust (excluded for 6-class task)
}

TESS_EMOTION_MAP: Dict[str, str] = {
    "neutral": "Neutral",
    "happy": "Happy",
    "sad": "Sad",
    "angry": "Angry",
    "fear": "Fear",
    "ps": "Surprise",
    "pleasant_surprise": "Surprise",
    "surprise": "Surprise",
}

SAVEE_EMOTION_MAP: Dict[str, str] = {
    "n": "Neutral",
    "h": "Happy",
    "sa": "Sad",
    "a": "Angry",
    "f": "Fear",
    "su": "Surprise",
    # "d" = disgust (excluded)
}

SUPPORTED_DATASETS: List[Dict[str, str]] = [
    {
        "id": "ravdess",
        "name": "RAVDESS",
        "full_name": "Ryerson Audio-Visual Database of Emotional Speech and Song",
        "speakers": "24 actors (gender-balanced)",
        "classes": "Neutral, Calm(->Neutral), Happy, Sad, Angry, Fear, Surprise",
        "directory": "datasets/RAVDESS",
    },
    {
        "id": "cremad",
        "name": "CREMA-D",
        "full_name": "Crowd-sourced Emotional Multimodal Actors Dataset",
        "speakers": "91 actors",
        "classes": "Neutral, Happy, Sad, Angry, Fear (no Surprise)",
        "directory": "datasets/CREMA-D",
    },
    {
        "id": "tess",
        "name": "TESS",
        "full_name": "Toronto Emotional Speech Set",
        "speakers": "2 actresses",
        "classes": "Neutral, Happy, Sad, Angry, Fear, Surprise",
        "directory": "datasets/TESS",
    },
    {
        "id": "savee",
        "name": "SAVEE",
        "full_name": "Surrey Audio-Visual Expressed Emotion",
        "speakers": "4 male actors",
        "classes": "Neutral, Happy, Sad, Angry, Fear, Surprise",
        "directory": "datasets/SAVEE",
    },
]

AUDIO_FEATURE_SCHEMA_VERSION = "acoustic-v1.0"
DEFAULT_SAMPLE_RATE = 16000
