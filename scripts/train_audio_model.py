"""CLI script to train & evaluate a speaker-independent audio emotion model."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.ml.train_audio_emotion import train_from_dataset  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Train a calibrated audio emotion classifier (SER).")
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["ravdess", "cremad", "tess", "savee"],
        help="Supported SER dataset identifier.",
    )
    parser.add_argument("--data-dir", required=True, help="Path to extracted dataset directory.")
    parser.add_argument(
        "--model",
        default="svm",
        choices=["svm", "rf", "mlp"],
        help="Classifier family.",
    )
    parser.add_argument(
        "--output",
        default=str(Path(__file__).resolve().parents[1] / "trained_models" / "audio_emotion_bundle.joblib"),
        help="Output path for trained joblib bundle.",
    )
    args = parser.parse_args()

    bundle = train_from_dataset(
        dataset_name=args.dataset,
        data_dir=args.data_dir,
        output_path=args.output,
        model_type=args.model,
    )
    print("\n=== Training Complete (Speaker-Independent Evaluation) ===")
    print(f"Model:       {bundle['model_name']} ({bundle['model_version']})")
    print(f"Temperature: {bundle['temperature']}")
    print(f"Output:      {args.output}")
    print(json.dumps(bundle["metrics"], indent=2))


if __name__ == "__main__":
    main()
