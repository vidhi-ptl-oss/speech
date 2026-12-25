# VoxSense AI — System Architecture

## High-Level Data Flow

```mermaid
flowchart LR
    U[User / Admin Browser] -->|HTTPS / JWT| FE[React + TypeScript + Tailwind + WaveSurfer + Recharts]
    FE -->|REST /api/*| NX[Nginx Reverse Proxy]
    NX --> API[FastAPI Backend]
    API --> AUTH[Auth / JWT / bcrypt / RBAC]
    API --> AUD[Audio Validation & DSP]
    AUD --> FEAT[9 Acoustic Features: MFCC, Chroma, Mel, ZCR, RMS, Centroid, Bandwidth, F0, Rate]
    AUD --> ASR[OpenAI Whisper ASR]
    ASR --> TXT[DistilRoBERTa 6-Class Emotion Transformer]
    FEAT --> SER[Trained Audio SER Bundle - Optional]
    TXT --> FUS[Reliability-Weighted Log-Opinion Fusion]
    SER --> FUS
    API --> DB[(PostgreSQL / SQLite)]
    API --> RPT[ReportLab PDF + Matplotlib + CSV]
```

## Security Controls

1. **Authentication**: bcrypt (12 rounds) password hashing; signed HS256 JWT access & refresh tokens with `jti` revocation table and refresh-token rotation.
2. **Authorization**: Strict server-side ownership checks on `/audio/{id}`, `/transcription/{id}`, `/history/{id}`, and `require_admin` dependency on `/api/admin/*`.
3. **Upload Hardening**: Allowed extension allowlist, 25 MB limit, magic-byte container validation (RIFF/WAVE, ID3/MP3, ftyp/M4A, WebM, OggS), sanitized filenames, UUID storage paths.
4. **Input & Error Hygiene**: Pydantic v2 validation, SQLAlchemy parameterized queries, global exception handler hiding stack traces, sliding-window IP rate limiting.
5. **Retention**: User-initiated deletion cascades across `transcriptions`, `emotion_predictions`, and deletes the underlying audio file from disk.

## Scientific Honesty & Calibration

- **Text emotion** uses `j-hartmann/emotion-english-distilroberta-base` (emotion taxonomy, not sentiment). `disgust` is preserved in `raw_model_probabilities` and excluded before 6-class renormalization.
- **Audio emotion** loads only real trained bundles produced by `scripts/train_audio_model.py` (speaker-independent `GroupShuffleSplit` + validation temperature scaling). When absent, the API returns `status: "model_not_configured"` and never fabricates confidence scores.
- **Hybrid fusion** applies an entropy-based reliability-weighted log-opinion pool when both modalities are available, and explicitly flags `partial` (`text_only_fallback` / `audio_only_fallback`) otherwise.
