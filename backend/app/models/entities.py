"""Database ORM models for VoxSense AI."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    """Registered user or administrator."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="user", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    audio_files: Mapped[List["AudioFile"]] = relationship(
        "AudioFile", back_populates="user", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[List["AuditLog"]] = relationship(
        "AuditLog", back_populates="user", cascade="all, delete-orphan"
    )


class AudioFile(Base):
    """Uploaded or live-recorded audio file metadata."""

    __tablename__ = "audio_files"
    __table_args__ = (
        Index("ix_audio_files_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    source: Mapped[str] = mapped_column(String(30), nullable=False, default="upload")  # upload | recording
    duration: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    format: Mapped[str] = mapped_column(String(20), nullable=False)
    sample_rate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    quality_label: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="audio_files")
    transcriptions: Mapped[List["Transcription"]] = relationship(
        "Transcription", back_populates="audio_file", cascade="all, delete-orphan"
    )


class Transcription(Base):
    """Speech-to-text transcription output tied to an audio file."""

    __tablename__ = "transcriptions"
    __table_args__ = (
        Index("ix_transcriptions_audio_created", "audio_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    audio_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("audio_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transcript: Mapped[str] = mapped_column(Text, nullable=False, default="")
    language: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    processing_time: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_edited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    audio_file: Mapped["AudioFile"] = relationship("AudioFile", back_populates="transcriptions")
    emotion_predictions: Mapped[List["EmotionPrediction"]] = relationship(
        "EmotionPrediction", back_populates="transcription", cascade="all, delete-orphan"
    )


class EmotionPrediction(Base):
    """Audio, text, and hybrid emotion prediction results for a transcription."""

    __tablename__ = "emotion_predictions"
    __table_args__ = (
        Index("ix_emotion_predictions_tx_created", "transcription_id", "created_at"),
        Index("ix_emotion_predictions_hybrid", "hybrid_emotion"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    transcription_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("transcriptions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    audio_emotion: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    text_emotion: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    hybrid_emotion: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    audio_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    text_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    hybrid_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    audio_status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    text_status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    hybrid_status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    probability_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    acoustic_features_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    text_analysis_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    fusion_details_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    model_version: Mapped[str] = mapped_column(String(120), nullable=False, default="v1.0")
    processing_time: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    transcription: Mapped["Transcription"] = relationship(
        "Transcription", back_populates="emotion_predictions"
    )


class AuditLog(Base):
    """Security and activity audit trail."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_user_ts", "user_id", "timestamp"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    resource_type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    resource_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)

    user: Mapped[Optional["User"]] = relationship("User", back_populates="audit_logs")


class RevokedToken(Base):
    """Revoked JWT token JTIs for secure logout & refresh-token rotation."""

    __tablename__ = "revoked_tokens"

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    token_type: Mapped[str] = mapped_column(String(20), nullable=False, default="access")
    revoked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
