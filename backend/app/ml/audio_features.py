"""Acoustic feature extraction (MFCC, Chroma, Mel Spectrogram, ZCR, RMS, Centroid, Bandwidth, Pitch/F0, Speech Rate).

Prefers librosa when available; falls back cleanly to a pure NumPy/SciPy DSP
implementation so all 9 acoustic feature groups are always computed from real audio.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy.fftpack import dct
from scipy.signal import find_peaks, get_window

from app.ml.constants import AUDIO_FEATURE_SCHEMA_VERSION, DEFAULT_SAMPLE_RATE

logger = logging.getLogger(__name__)

try:
    import librosa  # type: ignore

    _HAS_LIBROSA = True
except ImportError:
    librosa = None
    _HAS_LIBROSA = False


# ---------------------------------------------------------------------------
# Pure NumPy / SciPy DSP Helpers
# ---------------------------------------------------------------------------

def _hz_to_mel(hz: np.ndarray | float) -> np.ndarray | float:
    return 2595.0 * np.log10(1.0 + np.asarray(hz) / 700.0)


def _mel_to_hz(mel: np.ndarray | float) -> np.ndarray | float:
    return 700.0 * (10.0 ** (np.asarray(mel) / 2595.0) - 1.0)


def _frame_signal(y: np.ndarray, frame_length: int, hop_length: int) -> np.ndarray:
    if y.size < frame_length:
        y = np.pad(y, (0, frame_length - y.size), mode="constant")
    n_frames = 1 + (y.size - frame_length) // hop_length
    strides = (y.strides[0] * hop_length, y.strides[0])
    return np.lib.stride_tricks.as_strided(y, shape=(n_frames, frame_length), strides=strides).copy()


def _mel_filterbank(sr: int, n_fft: int, n_mels: int = 40, fmin: float = 0.0, fmax: float | None = None) -> np.ndarray:
    fmax = fmax or sr / 2.0
    mel_points = np.linspace(_hz_to_mel(fmin), _hz_to_mel(fmax), n_mels + 2)
    hz_points = _mel_to_hz(mel_points)
    bins = np.floor((n_fft + 1) * hz_points / sr).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1), dtype=np.float32)
    for m in range(1, n_mels + 1):
        left, center, right = bins[m - 1], bins[m], bins[m + 1]
        if center == left:
            center += 1
        if right == center:
            right += 1
        for k in range(max(0, left), min(center, fb.shape[1])):
            fb[m - 1, k] = (k - left) / max(1, (center - left))
        for k in range(max(0, center), min(right, fb.shape[1])):
            fb[m - 1, k] = (right - k) / max(1, (right - center))
    return fb


def _chroma_filterbank(sr: int, n_fft: int) -> np.ndarray:
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)
    fb = np.zeros((12, freqs.size), dtype=np.float32)
    valid = freqs > 27.5
    midi = np.zeros_like(freqs)
    midi[valid] = 69.0 + 12.0 * np.log2(freqs[valid] / 440.0)
    pitch_class = np.mod(np.round(midi).astype(int), 12)
    for idx in np.where(valid)[0]:
        fb[pitch_class[idx], idx] += 1.0
    col_sum = fb.sum(axis=1, keepdims=True) + 1e-8
    return fb / col_sum


def _estimate_f0_autocorr(y: np.ndarray, sr: int, frame_length: int = 1024, hop_length: int = 256) -> np.ndarray:
    """Autocorrelation-based F0 estimation restricted to human voice range (65–500 Hz)."""
    frames = _frame_signal(y, frame_length, hop_length)
    min_lag = max(1, int(sr / 500.0))
    max_lag = min(frame_length - 1, int(sr / 65.0))
    f0 = np.full(frames.shape[0], np.nan, dtype=np.float32)
    rms_all = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
    energy_thresh = max(0.008, float(np.percentile(rms_all, 30)) * 0.8)

    for i, frame in enumerate(frames):
        if rms_all[i] < energy_thresh:
            continue
        frame_z = frame - np.mean(frame)
        corr = np.correlate(frame_z, frame_z, mode="full")[frame_length - 1 :]
        if corr[0] <= 1e-8:
            continue
        corr = corr / corr[0]
        segment = corr[min_lag:max_lag]
        if segment.size == 0:
            continue
        peak_idx = int(np.argmax(segment))
        if segment[peak_idx] > 0.35:
            lag = peak_idx + min_lag
            f0[i] = float(sr) / float(lag)
    return f0


def _estimate_speech_rate(rms_env: np.ndarray, duration: float, hop_length: int, sr: int) -> Dict[str, float]:
    """Estimate syllable rate (peaks/sec) from smoothed RMS energy envelope."""
    if duration <= 0.1 or rms_env.size < 4:
        return {"syllables_per_sec": 0.0, "estimated_wpm": 0.0, "peak_count": 0}
    kernel = np.ones(5, dtype=np.float32) / 5.0
    smooth = np.convolve(rms_env, kernel, mode="same")
    thresh = max(float(np.mean(smooth) * 0.75), float(np.max(smooth) * 0.15))
    min_dist = max(1, int(0.11 * sr / hop_length))  # ~9 syllables/sec max
    peaks, _ = find_peaks(smooth, height=thresh, distance=min_dist)
    syllables_per_sec = float(len(peaks)) / duration
    # Average English word ≈ 1.45 syllables
    estimated_wpm = syllables_per_sec * 60.0 / 1.45
    return {
        "syllables_per_sec": round(syllables_per_sec, 2),
        "estimated_wpm": round(estimated_wpm, 1),
        "peak_count": int(len(peaks)),
    }


def _downsample_matrix(mat: np.ndarray, max_cols: int = 36) -> List[List[float]]:
    if mat.shape[1] <= max_cols:
        return [[round(float(v), 3) for v in row] for row in mat]
    idx = np.linspace(0, mat.shape[1] - 1, num=max_cols).astype(int)
    sub = mat[:, idx]
    return [[round(float(v), 3) for v in row] for row in sub]


def extract_acoustic_features(signal: np.ndarray, sr: int = DEFAULT_SAMPLE_RATE) -> Dict[str, Any]:
    """Extract all 9 acoustic feature groups plus compact visualization summaries."""
    y = np.asarray(signal, dtype=np.float32)
    if y.size == 0:
        raise ValueError("Cannot extract acoustic features from empty signal.")
    # Peak normalize softly without blowing up pure silence
    max_abs = float(np.max(np.abs(y)))
    if max_abs > 1e-4:
        y = y / max_abs

    duration = float(y.size) / float(sr)
    n_fft = 512 if sr <= 16000 else 1024
    hop_length = 256 if sr <= 16000 else 512
    n_mfcc = 13
    n_mels = 40

    backend_used = "librosa" if _HAS_LIBROSA else "scipy_dsp"

    if _HAS_LIBROSA:
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=n_mfcc, n_fft=n_fft, hop_length=hop_length)
        mel = librosa.feature.melspectrogram(y=y, sr=sr, n_fft=n_fft, hop_length=hop_length, n_mels=n_mels)
        mel_db = librosa.power_to_db(mel + 1e-10, ref=np.max)
        S = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop_length))
        chroma = librosa.feature.chroma_stft(S=S ** 2, sr=sr)
        zcr = librosa.feature.zero_crossing_rate(y, frame_length=n_fft, hop_length=hop_length)[0]
        rms = librosa.feature.rms(y=y, frame_length=n_fft, hop_length=hop_length)[0]
        centroid = librosa.feature.spectral_centroid(S=S, sr=sr)[0]
        bandwidth = librosa.feature.spectral_bandwidth(S=S, sr=sr)[0]
        try:
            f0 = librosa.yin(y, fmin=65, fmax=500, sr=sr, frame_length=max(1024, n_fft), hop_length=hop_length)
            # Filter unvoiced frames using RMS energy
            f0 = np.where(rms[: f0.size] > max(0.01, float(np.percentile(rms, 25))), f0, np.nan)
        except Exception:
            f0 = _estimate_f0_autocorr(y, sr, frame_length=1024, hop_length=hop_length)
    else:
        frames = _frame_signal(y, n_fft, hop_length)
        window = get_window("hann", n_fft, fftbins=True).astype(np.float32)
        windowed = frames * window
        mag = np.abs(np.fft.rfft(windowed, n=n_fft, axis=1)).T  # (freq_bins, n_frames)
        power = mag ** 2
        freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)[:, None]

        mel_fb = _mel_filterbank(sr, n_fft, n_mels=n_mels)
        mel = np.dot(mel_fb, power)
        mel_max = float(np.max(mel)) + 1e-10
        mel_db = 10.0 * np.log10(np.maximum(mel, 1e-10) / mel_max)
        log_mel = np.log(np.maximum(mel, 1e-10))
        mfcc = dct(log_mel, type=2, axis=0, norm="ortho")[:n_mfcc]

        chroma_fb = _chroma_filterbank(sr, n_fft)
        chroma_raw = np.dot(chroma_fb, mag)
        chroma = chroma_raw / (np.max(chroma_raw, axis=0, keepdims=True) + 1e-8)

        zcr = np.mean(np.abs(np.diff(np.signbit(frames), axis=1)), axis=1)
        rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)

        mag_sum = np.sum(mag, axis=0) + 1e-8
        centroid = np.sum(freqs * mag, axis=0) / mag_sum
        bandwidth = np.sqrt(np.sum(((freqs - centroid[None, :]) ** 2) * mag, axis=0) / mag_sum)
        f0 = _estimate_f0_autocorr(y, sr, frame_length=1024, hop_length=hop_length)

    voiced = f0[np.isfinite(f0) & (f0 >= 65.0) & (f0 <= 500.0)]
    pitch_stats = {
        "mean_hz": round(float(np.mean(voiced)), 2) if voiced.size else 0.0,
        "std_hz": round(float(np.std(voiced)), 2) if voiced.size else 0.0,
        "min_hz": round(float(np.min(voiced)), 2) if voiced.size else 0.0,
        "max_hz": round(float(np.max(voiced)), 2) if voiced.size else 0.0,
        "voiced_ratio": round(float(voiced.size) / max(1, f0.size), 3),
    }

    speech_rate = _estimate_speech_rate(rms, duration, hop_length, sr)

    mfcc_mean = [round(float(v), 4) for v in np.mean(mfcc, axis=1)]
    mfcc_std = [round(float(v), 4) for v in np.std(mfcc, axis=1)]
    chroma_mean = [round(float(v), 4) for v in np.mean(chroma, axis=1)]
    chroma_std = [round(float(v), 4) for v in np.std(chroma, axis=1)]
    mel_band_mean = [round(float(v), 3) for v in np.mean(mel_db, axis=1)]

    # Downsampled 20-band x 36-frame mel heatmap for clean dashboard visualization
    mel_vis = mel_db[::2, :] if mel_db.shape[0] >= 40 else mel_db
    mel_heatmap = _downsample_matrix(mel_vis, max_cols=36)

    # Compact time-series envelope for charts (max 40 points)
    n_pts = min(40, rms.size)
    ts_idx = np.linspace(0, rms.size - 1, num=n_pts).astype(int)
    rms_series = [round(float(rms[i]), 4) for i in ts_idx]
    zcr_series = [round(float(zcr[i]), 4) for i in ts_idx]
    centroid_series = [round(float(centroid[i]), 1) for i in ts_idx]

    note_names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

    return {
        "schema_version": AUDIO_FEATURE_SCHEMA_VERSION,
        "dsp_backend": backend_used,
        "sample_rate": int(sr),
        "duration": round(duration, 3),
        "mfcc": {
            "n_mfcc": n_mfcc,
            "mean": mfcc_mean,
            "std": mfcc_std,
        },
        "chroma": {
            "labels": note_names,
            "mean": chroma_mean,
            "std": chroma_std,
        },
        "mel_spectrogram": {
            "n_mels": n_mels,
            "band_mean_db": mel_band_mean,
            "heatmap": mel_heatmap,
        },
        "zero_crossing_rate": {
            "mean": round(float(np.mean(zcr)), 5),
            "std": round(float(np.std(zcr)), 5),
            "series": zcr_series,
        },
        "rms_energy": {
            "mean": round(float(np.mean(rms)), 5),
            "std": round(float(np.std(rms)), 5),
            "max": round(float(np.max(rms)), 5),
            "series": rms_series,
        },
        "spectral_centroid": {
            "mean_hz": round(float(np.mean(centroid)), 2),
            "std_hz": round(float(np.std(centroid)), 2),
            "series": centroid_series,
        },
        "spectral_bandwidth": {
            "mean_hz": round(float(np.mean(bandwidth)), 2),
            "std_hz": round(float(np.std(bandwidth)), 2),
        },
        "pitch_f0": pitch_stats,
        "speech_rate": speech_rate,
    }


def extract_feature_vector(signal: np.ndarray, sr: int = DEFAULT_SAMPLE_RATE) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Build a deterministic fixed-length feature vector for ML training & inference."""
    feats = extract_acoustic_features(signal, sr)
    vec: List[float] = []
    vec.extend(feats["mfcc"]["mean"])         # 13
    vec.extend(feats["mfcc"]["std"])          # 13
    vec.extend(feats["chroma"]["mean"])       # 12
    vec.extend(feats["chroma"]["std"])        # 12
    vec.extend(feats["mel_spectrogram"]["band_mean_db"])  # 40
    vec.extend([
        feats["zero_crossing_rate"]["mean"],
        feats["zero_crossing_rate"]["std"],
        feats["rms_energy"]["mean"],
        feats["rms_energy"]["std"],
        feats["rms_energy"]["max"],
        feats["spectral_centroid"]["mean_hz"],
        feats["spectral_centroid"]["std_hz"],
        feats["spectral_bandwidth"]["mean_hz"],
        feats["spectral_bandwidth"]["std_hz"],
        feats["pitch_f0"]["mean_hz"],
        feats["pitch_f0"]["std_hz"],
        feats["pitch_f0"]["min_hz"],
        feats["pitch_f0"]["max_hz"],
        feats["pitch_f0"]["voiced_ratio"],
        feats["speech_rate"]["syllables_per_sec"],
    ])  # 15
    # Total vector length = 105
    arr = np.nan_to_num(np.asarray(vec, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    return arr, feats
