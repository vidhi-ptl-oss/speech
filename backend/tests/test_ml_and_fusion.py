"""ML pipeline tests: acoustic features, missing SER model honesty, text emotion, hybrid fusion, training."""
from __future__ import annotations

import numpy as np

from app.ml.audio_emotion_model import audio_emotion_model
from app.ml.audio_features import extract_acoustic_features, extract_feature_vector
from app.ml.constants import EMOTION_CLASSES
from app.ml.hybrid_fusion import fuse_emotion_predictions
from app.ml.text_emotion_model import text_emotion_model
from app.ml.train_audio_emotion import train_and_evaluate
from app.utils.audio_io import make_sine_wav_bytes, load_audio_mono


def test_acoustic_feature_extraction_returns_all_9_groups(tmp_path):
    wav_path = tmp_path / "tone.wav"
    wav_path.write_bytes(make_sine_wav_bytes(freq=300.0, duration=1.5, sr=16000))
    signal, sr = load_audio_mono(wav_path)
    feats = extract_acoustic_features(signal, sr)

    assert len(feats["mfcc"]["mean"]) == 13
    assert len(feats["chroma"]["mean"]) == 12
    assert feats["mel_spectrogram"]["n_mels"] == 40
    assert "mean" in feats["zero_crossing_rate"]
    assert "mean" in feats["rms_energy"]
    assert feats["spectral_centroid"]["mean_hz"] > 0
    assert feats["spectral_bandwidth"]["mean_hz"] >= 0
    assert feats["pitch_f0"]["mean_hz"] > 200  # 300 Hz sine wave!
    assert "syllables_per_sec" in feats["speech_rate"]

    vec, _ = extract_feature_vector(signal, sr)
    assert vec.shape == (105,)
    assert np.all(np.isfinite(vec))


def test_audio_model_honestly_reports_not_configured():
    t = np.linspace(0.0, 1.0, 16000, endpoint=False)
    sig = (0.3 * np.sin(2 * np.pi * 240 * t)).astype(np.float32)
    res = audio_emotion_model.predict_from_signal(sig, 16000)
    assert res["status"] == "model_not_configured"
    assert res["predicted_emotion"] is None
    assert res["confidence"] is None
    assert res["probabilities"] == {}
    assert "mfcc" in res["acoustic_features"]


def test_real_text_emotion_transformer_inference():
    res = text_emotion_model.predict("I am absolutely thrilled and so happy about this wonderful news!")
    assert res["status"] == "completed"
    assert res["predicted_emotion"] == "Happy"
    assert res["confidence"] > 0.5
    assert set(res["probabilities"].keys()) == set(EMOTION_CLASSES)
    assert abs(sum(res["probabilities"].values()) - 1.0) < 1e-3
    assert len(res["emotional_keywords"]) >= 1


def test_hybrid_fusion_full_and_partial_fallback():
    audio_ok = {
        "status": "completed",
        "predicted_emotion": "Angry",
        "confidence": 0.72,
        "probabilities": {"Happy": 0.03, "Sad": 0.05, "Angry": 0.72, "Neutral": 0.10, "Fear": 0.06, "Surprise": 0.04},
        "metadata": {},
    }
    text_ok = {
        "status": "completed",
        "predicted_emotion": "Happy",
        "confidence": 0.65,
        "probabilities": {"Happy": 0.65, "Sad": 0.05, "Angry": 0.10, "Neutral": 0.12, "Fear": 0.03, "Surprise": 0.05},
        "metadata": {},
    }
    fused = fuse_emotion_predictions(audio_ok, text_ok)
    assert fused["status"] == "completed"
    assert fused["agreement"] is False
    assert fused["fusion_method"] == "reliability_weighted_log_opinion_pool"
    assert abs(sum(fused["hybrid_probabilities"].values()) - 1.0) < 1e-3
    assert "Angry" in fused["prediction_difference"]

    # Missing audio -> honest partial fallback
    audio_missing = {"status": "model_not_configured", "message": "No SER model", "probabilities": {}}
    fallback = fuse_emotion_predictions(audio_missing, text_ok)
    assert fallback["status"] == "partial"
    assert fallback["fusion_method"] == "text_only_fallback"
    assert fallback["hybrid_emotion"] == "Happy"
    assert fallback["agreement"] is None


def test_speaker_independent_training_pipeline(tmp_path):
    rng = np.random.default_rng(7)
    n_speakers = 6
    samples_per_speaker = 12
    X_list, y_list, g_list = [], [], []
    classes = ["Happy", "Sad", "Angry"]
    for spk in range(n_speakers):
        for i in range(samples_per_speaker):
            cls = i % len(classes)
            base = np.zeros(105, dtype=np.float32)
            base[cls * 3] = 4.0
            X_list.append(base + rng.normal(0, 0.5, size=105).astype(np.float32))
            y_list.append(cls)
            g_list.append(f"spk_{spk}")

    out_file = tmp_path / "test_ser.joblib"
    bundle = train_and_evaluate(
        X=np.vstack(X_list),
        y=np.asarray(y_list),
        groups=np.asarray(g_list),
        classes=classes,
        model_type="svm",
        dataset_name="unit-test-only",
        output_path=out_file,
    )
    assert out_file.exists()
    assert bundle["speaker_independent"] is True
    assert 0.0 <= bundle["metrics"]["macro_f1"] <= 1.0
    assert bundle["temperature"] > 0
