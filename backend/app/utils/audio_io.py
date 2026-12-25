"""Safe audio validation, decoding, and quality assessment utilities."""
from __future__ import annotations

import io
import math
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Dict, Tuple

import numpy as np

from app.ml.constants import DEFAULT_SAMPLE_RATE


class AudioValidationError(ValueError):
    """Raised when an uploaded audio file is empty, corrupted, or unsupported."""


def validate_audio_magic_bytes(data: bytes, extension: str) -> None:
    """Validate basic file header signatures to prevent disguised non-audio uploads."""
    if not data or len(data) < 12:
        raise AudioValidationError("Audio file is empty or too small to be valid audio.")

    ext = extension.lower().lstrip(".")
    head = data[:16]

    if ext == "wav":
        if not (head.startswith(b"RIFF") and data[8:12] == b"WAVE"):
            raise AudioValidationError("Invalid WAV file header.")
    elif ext == "mp3":
        is_id3 = head.startswith(b"ID3")
        is_sync = head[0] == 0xFF and (head[1] & 0xE0) == 0xE0
        if not (is_id3 or is_sync):
            raise AudioValidationError("Invalid MP3 file header.")
    elif ext == "m4a":
        if b"ftyp" not in data[:32]:
            raise AudioValidationError("Invalid M4A/MP4 container header.")
    elif ext == "webm":
        if not head.startswith(b"\x1a\x45\xdf\xa3"):
            raise AudioValidationError("Invalid WebM container header.")
    elif ext == "ogg":
        if not head.startswith(b"OggS"):
            raise AudioValidationError("Invalid OGG container header.")
    else:
        raise AudioValidationError(f"Unsupported audio format: .{ext}")


def _decode_wav_stdlib(file_path: Path, target_sr: int) -> Tuple[np.ndarray, int]:
    """Decode standard PCM WAV files using Python's built-in wave module."""
    with wave.open(str(file_path), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        if n_frames == 0 or sr <= 0:
            raise AudioValidationError("Audio file contains no frames.")
        raw = wf.readframes(n_frames)

    if sampwidth == 1:
        samples = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 2:
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 3:
        raw_u8 = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        vals = (
            raw_u8[:, 0].astype(np.int32)
            | (raw_u8[:, 1].astype(np.int32) << 8)
            | (raw_u8[:, 2].astype(np.int32) << 16)
        )
        vals = np.where(vals >= 0x800000, vals - 0x1000000, vals)
        samples = vals.astype(np.float32) / 8388608.0
    elif sampwidth == 4:
        samples = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise AudioValidationError(f"Unsupported WAV sample width: {sampwidth * 8}-bit.")

    if n_channels > 1:
        samples = samples.reshape(-1, n_channels).mean(axis=1)

    if sr != target_sr:
        duration = len(samples) / float(sr)
        target_len = max(1, int(round(duration * target_sr)))
        x_old = np.linspace(0.0, 1.0, num=len(samples), endpoint=False)
        x_new = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
        samples = np.interp(x_new, x_old, samples).astype(np.float32)
        sr = target_sr

    return np.clip(samples, -1.0, 1.0).astype(np.float32), sr


def _decode_with_ffmpeg(file_path: Path, target_sr: int) -> Tuple[np.ndarray, int]:
    """Decode any audio container via ffmpeg into mono float32 PCM."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        try:
            import imageio_ffmpeg

            ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception as exc:
            raise AudioValidationError(
                "ffmpeg is required to decode non-WAV audio files."
            ) from exc

    cmd = [
        ffmpeg_bin,
        "-nostdin",
        "-threads",
        "0",
        "-i",
        str(file_path),
        "-f",
        "s16le",
        "-ac",
        "1",
        "-acodec",
        "pcm_s16le",
        "-ar",
        str(target_sr),
        "-",
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    if proc.returncode != 0 or not proc.stdout:
        err = proc.stderr.decode("utf-8", errors="ignore")[-300:]
        raise AudioValidationError(f"Failed to decode audio file: {err.strip() or 'corrupted stream'}")

    samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    if samples.size == 0:
        raise AudioValidationError("Decoded audio contains no samples.")
    return np.clip(samples, -1.0, 1.0).astype(np.float32), target_sr


def load_audio_mono(file_path: str | Path, target_sr: int = DEFAULT_SAMPLE_RATE) -> Tuple[np.ndarray, int]:
    """Load an audio file as a mono float32 numpy waveform at target_sr."""
    path = Path(file_path)
    if not path.exists() or path.stat().st_size == 0:
        raise AudioValidationError("Audio file does not exist or is empty.")

    if path.suffix.lower() == ".wav":
        try:
            return _decode_wav_stdlib(path, target_sr)
        except Exception:
            pass

    try:
        import librosa  # type: ignore

        y, sr = librosa.load(str(path), sr=target_sr, mono=True)
        if y.size == 0:
            raise AudioValidationError("Audio file contains no samples.")
        return np.clip(y.astype(np.float32), -1.0, 1.0), int(sr)
    except AudioValidationError:
        raise
    except Exception:
        return _decode_with_ffmpeg(path, target_sr)


def assess_audio_quality(signal: np.ndarray, sr: int) -> Dict[str, object]:
    """Compute objective audio quality metrics (duration, RMS dB, clipping, silence, SNR estimate)."""
    if signal.size == 0 or sr <= 0:
        return {
            "duration": 0.0,
            "sample_rate": sr,
            "rms_db": -96.0,
            "peak": 0.0,
            "clipping_ratio": 0.0,
            "silence_ratio": 1.0,
            "estimated_snr_db": 0.0,
            "quality_score": 0.0,
            "quality_label": "Silent",
        }

    duration = float(signal.size) / float(sr)
    peak = float(np.max(np.abs(signal)))
    rms = float(np.sqrt(np.mean(signal ** 2) + 1e-12))
    rms_db = 20.0 * math.log10(max(rms, 1e-6))
    clipping_ratio = float(np.mean(np.abs(signal) >= 0.99))

    frame_len = max(1, int(0.025 * sr))
    n_frames = max(1, signal.size // frame_len)
    trimmed = signal[: n_frames * frame_len].reshape(n_frames, frame_len)
    frame_rms = np.sqrt(np.mean(trimmed ** 2, axis=1) + 1e-12)
    silence_thresh = max(0.004, peak * 0.03)
    silence_ratio = float(np.mean(frame_rms < silence_thresh))

    noise_floor = float(np.percentile(frame_rms, 15))
    speech_level = float(np.percentile(frame_rms, 90))
    snr_db = 20.0 * math.log10(max(speech_level, 1e-6) / max(noise_floor, 1e-6))
    snr_db = max(0.0, min(60.0, snr_db))

    score = 100.0
    if rms_db < -40.0:
        score -= min(55.0, (-40.0 - rms_db) * 1.8)
    if clipping_ratio > 0.005:
        score -= min(35.0, clipping_ratio * 600.0)
    if silence_ratio > 0.7:
        score -= min(35.0, (silence_ratio - 0.7) * 120.0)
    if snr_db < 15.0:
        score -= min(25.0, (15.0 - snr_db) * 1.8)
    if duration < 0.5:
        score -= 20.0
    score = float(max(0.0, min(100.0, round(score, 1))))

    if rms < 1e-4 or silence_ratio >= 0.98:
        label = "Silent"
        score = min(score, 10.0)
    elif score >= 80:
        label = "Excellent"
    elif score >= 62:
        label = "Good"
    elif score >= 40:
        label = "Fair"
    else:
        label = "Poor"

    return {
        "duration": round(duration, 3),
        "sample_rate": int(sr),
        "rms_db": round(rms_db, 2),
        "peak": round(peak, 4),
        "clipping_ratio": round(clipping_ratio, 5),
        "silence_ratio": round(silence_ratio, 4),
        "estimated_snr_db": round(snr_db, 2),
        "quality_score": score,
        "quality_label": label,
    }


def make_sine_wav_bytes(freq: float = 440.0, duration: float = 1.5, sr: int = 16000, amplitude: float = 0.35) -> bytes:
    """Create a valid PCM WAV byte buffer (useful for tests)."""
    t = np.linspace(0.0, duration, int(sr * duration), endpoint=False)
    wave_data = (amplitude * np.sin(2.0 * np.pi * freq * t) * 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(wave_data.tobytes())
    return buf.getvalue()
