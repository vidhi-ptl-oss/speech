"""FastAPI entry point for VoxSense AI — Speech-to-Text Emotion Detection & Voice Analytics."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, analytics, audio, auth, emotion, history, nlp, reports, transcription
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging_config import setup_logging
from app.core.rate_limit import RateLimitMiddleware
from app.database.session import SessionLocal, init_db
from app.ml.audio_emotion_model import audio_emotion_model
from app.ml.text_emotion_model import text_emotion_model
from app.ml.whisper_asr import whisper_asr
from app.services.auth_service import ensure_initial_admin

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(debug=settings.debug)
    logger.info("Initializing %s (%s)", settings.app_name, settings.app_env)
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    init_db()

    if settings.initial_admin_password:
        with SessionLocal() as db:
            ensure_initial_admin(
                db,
                email=settings.initial_admin_email,
                password=settings.initial_admin_password,
                full_name=settings.initial_admin_name,
            )

    if settings.preload_models:
        logger.info("Preloading ML models...")
        text_emotion_model.load()
        audio_emotion_model.load()
        whisper_asr.load()
    else:
        audio_emotion_model.load()

    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "Enterprise Speech-to-Text Emotion Detection and Voice Analytics API. "
            "Combines OpenAI Whisper ASR, transformer-based text emotion classification, "
            "real acoustic feature extraction, optional trained SER models, and calibrated hybrid fusion."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )
    app.add_middleware(RateLimitMiddleware)
    register_exception_handlers(app)

    prefix = settings.api_prefix
    app.include_router(auth.router, prefix=prefix)
    app.include_router(audio.router, prefix=prefix)
    app.include_router(transcription.router, prefix=prefix)
    app.include_router(emotion.router, prefix=prefix)
    app.include_router(analytics.router, prefix=prefix)
    app.include_router(history.router, prefix=prefix)
    app.include_router(reports.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(nlp.router, prefix=prefix)

    @app.get("/", tags=["Health"])
    def root():
        return {"service": settings.app_name, "version": "1.0.0", "docs": "/docs"}

    @app.get("/health", tags=["Health"])
    def health():
        return {
            "status": "healthy",
            "environment": settings.app_env,
            "models": {
                "whisper": whisper_asr.status_info["status"],
                "text_emotion": text_emotion_model.status_info["status"],
                "audio_emotion": audio_emotion_model.status_info["status"],
            },
        }

    return app


app = create_app()
