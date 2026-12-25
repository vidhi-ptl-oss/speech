# VoxSense AI — Speech-to-Text Emotion Detection & Voice Analytics System

An enterprise-grade, full-stack multimodal voice analytics web application built with **React + TypeScript + Tailwind CSS + Recharts + WaveSurfer.js** on the frontend and **FastAPI + SQLAlchemy + Alembic + PostgreSQL + OpenAI Whisper + Hugging Face Transformers + Scikit-learn/SciPy** on the backend.

## Key Features

- **10 Complete Enterprise Screens**: Login, Registration, Main Dashboard, Live Voice Analysis (real-time microphone waveform), Audio Upload (drag-and-drop + WaveSurfer preview), Speech-to-Text Results (editable & re-analyzable), Voice Emotion Analysis (6 emotion cards + 9 acoustic features + Mel spectrogram heatmap), Text Emotion Analysis (transformer probabilities + keywords + linguistic stats), Hybrid Emotion Analytics (side-by-side comparison + agreement/disagreement + delta table), and Reports/History/Admin Panel.
- **6 Canonical Emotion Classes**: `Happy`, `Sad`, `Angry`, `Neutral`, `Fear`, `Surprise`.
- **Real Speech-to-Text**: Local OpenAI Whisper (`base` by default, multilingual) with language detection and `avg_logprob`-based confidence proxy.
- **Real Text Emotion Classification**: `j-hartmann/emotion-english-distilroberta-base` (true emotion classification, distinct from sentiment analysis).
- **Real Acoustic DSP Extraction**: Computes all 9 requested feature groups from real audio — **MFCC (13)**, **Chroma (12)**, **Mel Spectrogram (40 bands)**, **Zero Crossing Rate**, **RMS Energy**, **Spectral Centroid**, **Spectral Bandwidth**, **Pitch / F0**, and **Speech Rate** (prefers `librosa`; cleanly uses NumPy/SciPy DSP fallback).
- **Honest Audio SER & Calibrated Hybrid Fusion**: Includes a full speaker-independent training & temperature-calibration pipeline for **RAVDESS, CREMA-D, TESS, and SAVEE**. If no trained SER bundle is placed in `trained_models/`, the system explicitly reports `model_not_configured` (zero fabricated predictions or metrics) and transparently runs `text_only_fallback` in Hybrid mode.
- **Security & RBAC**: JWT access + refresh token rotation, `bcrypt` hashing, `revoked_tokens` logout blacklist, role-based access control enforced server-side, magic-byte audio upload validation, rate limiting, and audit logs.
- **Reports**: Filtered CSV downloads and executive PDF exports (ReportLab + embedded Matplotlib chart).

## Project Structure

```text
speech-emotion-ai/
├── frontend/             # React + TypeScript + Tailwind + Recharts + WaveSurfer.js
├── backend/              # FastAPI, SQLAlchemy, Alembic, ML pipelines, ReportLab PDF, pytest
│   ├── alembic/          # Database migrations (0001_initial_schema.py)
│   ├── app/
│   │   ├── api/          # REST routers (auth, audio, transcription, emotion, analytics, history, reports, admin)
│   │   ├── core/         # Config, JWT/bcrypt security, rate limiter, exception handlers
│   │   ├── database/     # SQLAlchemy engine & session (PostgreSQL + SQLite dev fallback)
│   │   ├── ml/           # Whisper ASR, DistilRoBERTa, DSP features, SER loader, training, hybrid fusion
│   │   ├── models/       # ORM tables (users, audio_files, transcriptions, emotion_predictions, audit_logs, revoked_tokens)
│   │   ├── reports/      # Enterprise PDF builder
│   │   ├── schemas/      # Pydantic v2 schemas
│   │   ├── services/     # Modular business services
│   │   └── utils/        # Safe audio validation, decoding, quality scoring
│   └── tests/            # Comprehensive pytest suite
├── datasets/             # RAVDESS / CREMA-D / TESS / SAVEE drop directory
├── trained_models/       # Saved calibrated SER joblib bundles
├── scripts/              # train_audio_model.py, seed_admin.py, start_local.ps1
├── docker/nginx.conf     # Production reverse proxy config
├── docs/ARCHITECTURE.md
├── docker-compose.yml
└── .env.example
```

## Quick Start (Local Development)

### 1. Environment Setup

```bash
cp .env.example .env
```

Edit `.env` and set a strong random `SECRET_KEY` (and optional `INITIAL_ADMIN_PASSWORD`).

### 2. Backend

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn main:app --reload --port 8000
```

> **Note**: By default `.env.example` uses SQLite (`voxsense.db`) for zero-friction local startup. Set `DATABASE_URL=postgresql+psycopg2://...` for PostgreSQL and run `alembic upgrade head`.

Seed an admin user anytime:

```bash
python scripts/seed_admin.py --email admin@voxsense.ai --password "YourStrongPassword123"
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` and `/health` to `http://127.0.0.1:8000`.

## Training the Audio Emotion Model (SER)

Download one of the supported datasets (e.g., RAVDESS) into `datasets/RAVDESS`, then run:

```bash
python scripts/train_audio_model.py \
  --dataset ravdess \
  --data-dir datasets/RAVDESS \
  --model svm \
  --output trained_models/audio_emotion_bundle.joblib
```

This performs:
- Speaker-independent 70/15/15 train/val/test split (`GroupShuffleSplit`) to prevent data leakage
- Feature extraction (105-dim acoustic vector)
- Temperature scaling calibration fitted on the validation set
- Full evaluation metrics saved in the bundle (`accuracy`, `macro_precision`, `macro_recall`, `macro_f1`, `confusion_matrix`, `roc_auc_ovr`)

## Docker Compose Deployment (PostgreSQL + Backend + Nginx Frontend)

```bash
cp .env.example .env
docker compose up --build -d
```

- Frontend: `http://localhost`
- Backend API Docs (Swagger): `http://localhost:8000/docs`
- PostgreSQL runs internally with persistent volume `pgdata`

## Testing

```bash
cd backend
pytest -v
```

Frontend production build & type-check:

```bash
cd frontend
npm run build
```

## API Overview

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/auth/register` | Public | Register new user |
| `POST` | `/api/auth/login` | Public | Issue JWT access & refresh tokens |
| `POST` | `/api/auth/refresh` | Public | Rotate refresh token |
| `POST` | `/api/auth/logout` | User | Revoke current access token |
| `GET` | `/api/auth/me` | User | Current user profile |
| `POST` | `/api/audio/upload` | User | Upload WAV/MP3/M4A/WebM/OGG |
| `POST` | `/api/audio/recording` | User | Upload live mic capture |
| `GET` | `/api/audio/{id}` | Owner/Admin | Audio metadata & quality |
| `GET` | `/api/audio/{id}/stream` | Owner/Admin | Authorized audio stream |
| `POST` | `/api/transcription/analyze` | Owner/Admin | Run Whisper ASR |
| `PUT` | `/api/transcription/{id}` | Owner/Admin | Edit transcript |
| `POST` | `/api/emotion/audio` | Owner/Admin | Acoustic features + SER inference |
| `POST` | `/api/emotion/text` | User | Transformer text emotion |
| `POST` | `/api/emotion/hybrid` | Owner/Admin | Calibrated multimodal fusion |
| `GET` | `/api/analytics/dashboard` | User | KPIs, distributions, trends, model status |
| `GET` | `/api/history` | User | Searchable paginated history |
| `GET` | `/api/history/{id}` | Owner/Admin | Full analysis breakdown |
| `DELETE` | `/api/history/{id}` | Owner/Admin | Delete record & audio file |
| `GET` | `/api/reports/csv` | User | Download filtered CSV report |
| `GET` | `/api/reports/pdf` | User | Download branded PDF report |
| `GET` | `/api/admin/users` | Admin | List all users |
| `PATCH` | `/api/admin/users/{id}` | Admin | Update user role / active status |
| `GET` | `/api/admin/metrics` | Admin | System metrics, datasets, audit logs |
| `GET` | `/api/admin/models` | Admin | Live ML model readiness & metrics |

## Known Limitations

- Audio emotion classification requires training a SER bundle on RAVDESS/CREMA-D/TESS/SAVEE; none is bundled by default to avoid shipping unverified weights.
- `j-hartmann/emotion-english-distilroberta-base` is English-focused; non-English Whisper transcripts should use a multilingual emotion transformer.
- Password reset endpoint logs/queues the request without sending email until an SMTP provider is configured.
