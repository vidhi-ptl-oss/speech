# Trained Models Directory

The backend loads a validated audio emotion model bundle from:

`trained_models/audio_emotion_bundle.joblib` (or the path configured in `AUDIO_EMOTION_MODEL_PATH`).

If no trained model bundle exists at startup, the API does **not** fabricate predictions.
Instead, it explicitly reports `status: "model_not_configured"` with instructions to train a model using:

```bash
python scripts/train_audio_model.py --dataset ravdess --data-dir datasets/RAVDESS --output trained_models/audio_emotion_bundle.joblib
```

Every saved bundle stores:
- Model artifact (`sklearn` pipeline or PyTorch state dict reference)
- Feature schema & version
- Speaker-independent evaluation metrics (Accuracy, Precision, Recall, F1, Confusion Matrix, ROC-AUC)
- Calibration temperature scalar (fitted on validation split)
- Training dataset metadata & timestamp
