"""Speaker-independent audio emotion model training, calibration, and evaluation pipeline.

Supports SVM (RBF), MLP, Random Forest, and PyTorch 1D-CNN+BiLSTM wrapper training
on RAVDESS, CREMA-D, TESS, and SAVEE datasets. Fits temperature scaling on the
validation split to produce calibrated confidence scores.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, label_binarize
from sklearn.svm import SVC

from app.ml.audio_features import extract_feature_vector
from app.ml.constants import AUDIO_FEATURE_SCHEMA_VERSION, EMOTION_CLASSES
from app.ml.datasets import AudioSampleRecord, load_dataset
from app.utils.audio_io import load_audio_mono

logger = logging.getLogger(__name__)


def _fit_temperature(val_probs: np.ndarray, y_val: np.ndarray, n_classes: int) -> float:
    """Optimize temperature scalar T > 0 to minimize validation NLL."""
    eps = 1e-8
    logits = np.log(np.clip(val_probs, eps, 1.0))

    def nll(temp: float) -> float:
        scaled = logits / temp
        scaled = scaled - np.max(scaled, axis=1, keepdims=True)
        exp_s = np.exp(scaled)
        p = exp_s / np.sum(exp_s, axis=1, keepdims=True)
        return float(log_loss(y_val, p, labels=list(range(n_classes))))

    res = minimize_scalar(nll, bounds=(0.25, 5.0), method="bounded")
    return float(round(res.x, 4)) if res.success else 1.0


def _build_pipeline(model_type: str, random_state: int = 42) -> Tuple[Pipeline, str]:
    mt = model_type.lower()
    if mt == "svm":
        clf = SVC(C=2.5, kernel="rbf", probability=True, class_weight="balanced", random_state=random_state)
        return Pipeline([("scaler", StandardScaler()), ("clf", clf)]), "Acoustic SVM (RBF)"
    if mt == "rf":
        clf = RandomForestClassifier(
            n_estimators=300, max_depth=18, class_weight="balanced", random_state=random_state, n_jobs=-1
        )
        return Pipeline([("scaler", StandardScaler()), ("clf", clf)]), "Acoustic Random Forest"
    if mt == "mlp":
        clf = MLPClassifier(
            hidden_layer_sizes=(256, 128),
            alpha=1e-3,
            max_iter=400,
            early_stopping=True,
            random_state=random_state,
        )
        return Pipeline([("scaler", StandardScaler()), ("clf", clf)]), "Acoustic Deep MLP"
    raise ValueError(f"Unsupported model_type '{model_type}'. Choose from: svm, rf, mlp.")


def train_and_evaluate(
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    classes: List[str],
    model_type: str = "svm",
    dataset_name: str = "custom",
    output_path: str | Path = "trained_models/audio_emotion_bundle.joblib",
) -> Dict[str, Any]:
    """Run speaker-independent train/val/test split, fit, calibrate, evaluate, and save bundle."""
    unique_speakers = np.unique(groups)
    speaker_independent = len(unique_speakers) >= 3
    if not speaker_independent:
        raise ValueError(
            f"Need at least 3 distinct speakers for leak-free speaker-independent splitting (got {len(unique_speakers)})."
        )

    # 70 / 15 / 15 speaker-level split
    gss_test = GroupShuffleSplit(n_splits=1, test_size=0.15, random_state=42)
    train_val_idx, test_idx = next(gss_test.split(X, y, groups))

    gss_val = GroupShuffleSplit(n_splits=1, test_size=0.18, random_state=42)
    train_rel, val_rel = next(gss_val.split(X[train_val_idx], y[train_val_idx], groups[train_val_idx]))
    train_idx = train_val_idx[train_rel]
    val_idx = train_val_idx[val_rel]

    pipeline, display_name = _build_pipeline(model_type)
    pipeline.fit(X[train_idx], y[train_idx])

    val_probs = pipeline.predict_proba(X[val_idx])
    temperature = _fit_temperature(val_probs, y[val_idx], n_classes=len(classes))

    raw_test_probs = pipeline.predict_proba(X[test_idx])
    eps = 1e-8
    logits = np.log(np.clip(raw_test_probs, eps, 1.0)) / temperature
    logits = logits - np.max(logits, axis=1, keepdims=True)
    cal_test_probs = np.exp(logits) / np.sum(np.exp(logits), axis=1, keepdims=True)
    y_test = y[test_idx]
    y_pred = np.argmax(cal_test_probs, axis=1)

    labels_idx = list(range(len(classes)))
    acc = float(accuracy_score(y_test, y_pred))
    prec = float(precision_score(y_test, y_pred, average="macro", zero_division=0))
    rec = float(recall_score(y_test, y_pred, average="macro", zero_division=0))
    f1 = float(f1_score(y_test, y_pred, average="macro", zero_division=0))
    cm = confusion_matrix(y_test, y_pred, labels=labels_idx).tolist()

    roc_auc: float | None = None
    try:
        y_bin = label_binarize(y_test, classes=labels_idx)
        if y_bin.shape[1] == len(classes) and len(np.unique(y_test)) > 1:
            roc_auc = float(roc_auc_score(y_bin, cal_test_probs, average="macro", multi_class="ovr"))
    except Exception:
        roc_auc = None

    report = classification_report(
        y_test, y_pred, labels=labels_idx, target_names=classes, output_dict=True, zero_division=0
    )

    metrics = {
        "accuracy": round(acc, 4),
        "macro_precision": round(prec, 4),
        "macro_recall": round(rec, 4),
        "macro_f1": round(f1, 4),
        "roc_auc_ovr": round(roc_auc, 4) if roc_auc is not None else None,
        "confusion_matrix": cm,
        "classes": classes,
        "per_class": {
            c: {
                "precision": round(report[c]["precision"], 4),
                "recall": round(report[c]["recall"], 4),
                "f1": round(report[c]["f1-score"], 4),
                "support": int(report[c]["support"]),
            }
            for c in classes
            if c in report
        },
        "split_sizes": {
            "train": int(len(train_idx)),
            "validation": int(len(val_idx)),
            "test": int(len(test_idx)),
        },
    }

    bundle = {
        "pipeline": pipeline,
        "classes": classes,
        "model_name": display_name,
        "model_version": f"{model_type.lower()}-{dataset_name.lower()}-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
        "feature_schema_version": AUDIO_FEATURE_SCHEMA_VERSION,
        "temperature": temperature,
        "dataset": dataset_name,
        "speaker_independent": speaker_independent,
        "metrics": metrics,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, out)
    logger.info("Saved audio emotion model bundle to %s (test F1=%.4f)", out, f1)
    return bundle


def train_from_dataset(
    dataset_name: str,
    data_dir: str | Path,
    output_path: str | Path,
    model_type: str = "svm",
) -> Dict[str, Any]:
    records: List[AudioSampleRecord] = load_dataset(dataset_name, data_dir)
    if not records:
        raise RuntimeError(f"No valid audio samples found for '{dataset_name}' in '{data_dir}'.")

    X_list: List[np.ndarray] = []
    y_list: List[int] = []
    groups_list: List[str] = []

    present_classes = sorted({r.emotion for r in records}, key=lambda e: EMOTION_CLASSES.index(e))
    class_to_idx = {c: i for i, c in enumerate(present_classes)}

    for rec in records:
        try:
            signal, sr = load_audio_mono(rec.path)
            vec, _ = extract_feature_vector(signal, sr)
            X_list.append(vec)
            y_list.append(class_to_idx[rec.emotion])
            groups_list.append(rec.speaker_id)
        except Exception as exc:
            logger.warning("Skipping %s: %s", rec.path, exc)

    if len(X_list) < 12:
        raise RuntimeError(f"Too few readable audio samples ({len(X_list)}) to train.")

    return train_and_evaluate(
        X=np.vstack(X_list),
        y=np.asarray(y_list, dtype=np.int64),
        groups=np.asarray(groups_list),
        classes=present_classes,
        model_type=model_type,
        dataset_name=dataset_name,
        output_path=output_path,
    )
