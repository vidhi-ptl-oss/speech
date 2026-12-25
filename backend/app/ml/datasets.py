"""Dataset parsers for RAVDESS, CREMA-D, TESS, and SAVEE with speaker IDs for leak-free splitting."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List

from app.ml.constants import (
    CREMAD_EMOTION_MAP,
    RAVDESS_EMOTION_MAP,
    SAVEE_EMOTION_MAP,
    TESS_EMOTION_MAP,
)


@dataclass
class AudioSampleRecord:
    path: Path
    emotion: str
    speaker_id: str
    dataset: str


def load_ravdess(data_dir: str | Path) -> List[AudioSampleRecord]:
    """Parse RAVDESS filename pattern: modality-vocal-emotion-intensity-statement-rep-actor.wav."""
    root = Path(data_dir)
    records: List[AudioSampleRecord] = []
    for wav in sorted(root.rglob("*.wav")):
        parts = wav.stem.split("-")
        if len(parts) != 7:
            continue
        emo_code, actor_code = parts[2], parts[6]
        emotion = RAVDESS_EMOTION_MAP.get(emo_code)
        if not emotion:
            continue
        records.append(
            AudioSampleRecord(path=wav, emotion=emotion, speaker_id=f"ravdess_{actor_code}", dataset="RAVDESS")
        )
    return records


def load_cremad(data_dir: str | Path) -> List[AudioSampleRecord]:
    """Parse CREMA-D filename pattern: 1001_DFA_ANG_XX.wav."""
    root = Path(data_dir)
    records: List[AudioSampleRecord] = []
    for wav in sorted(root.rglob("*.wav")):
        parts = wav.stem.split("_")
        if len(parts) < 3:
            continue
        speaker, emo_code = parts[0], parts[2].upper()
        emotion = CREMAD_EMOTION_MAP.get(emo_code)
        if not emotion:
            continue
        records.append(
            AudioSampleRecord(path=wav, emotion=emotion, speaker_id=f"cremad_{speaker}", dataset="CREMA-D")
        )
    return records


def load_tess(data_dir: str | Path) -> List[AudioSampleRecord]:
    """Parse TESS folder/filename pattern: OAF_angry/OAF_back_angry.wav."""
    root = Path(data_dir)
    records: List[AudioSampleRecord] = []
    for wav in sorted(root.rglob("*.wav")):
        parts = wav.stem.lower().split("_")
        if len(parts) < 3:
            continue
        speaker = parts[0]
        emo_key = parts[-1]
        if emo_key == "surprise" and len(parts) >= 4 and parts[-2] == "pleasant":
            emo_key = "pleasant_surprise"
        emotion = TESS_EMOTION_MAP.get(emo_key)
        if not emotion:
            continue
        records.append(
            AudioSampleRecord(path=wav, emotion=emotion, speaker_id=f"tess_{speaker}", dataset="TESS")
        )
    return records


def load_savee(data_dir: str | Path) -> List[AudioSampleRecord]:
    """Parse SAVEE filename pattern: DC_a01.wav or DC_sa01.wav."""
    root = Path(data_dir)
    records: List[AudioSampleRecord] = []
    pat = re.compile(r"^([A-Za-z]{2})_([a-z]{1,2})\d+$")
    for wav in sorted(root.rglob("*.wav")):
        m = pat.match(wav.stem)
        if not m:
            continue
        speaker, emo_code = m.group(1), m.group(2).lower()
        emotion = SAVEE_EMOTION_MAP.get(emo_code)
        if not emotion:
            continue
        records.append(
            AudioSampleRecord(path=wav, emotion=emotion, speaker_id=f"savee_{speaker}", dataset="SAVEE")
        )
    return records


def load_dataset(name: str, data_dir: str | Path) -> List[AudioSampleRecord]:
    loaders = {
        "ravdess": load_ravdess,
        "cremad": load_cremad,
        "crema-d": load_cremad,
        "tess": load_tess,
        "savee": load_savee,
    }
    key = name.strip().lower()
    if key not in loaders:
        raise ValueError(f"Unsupported dataset '{name}'. Choose from: ravdess, cremad, tess, savee.")
    return loaders[key](data_dir)
