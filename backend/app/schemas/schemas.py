"""Pydantic v2 request and response schemas."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------------------------------------------------------------------------
# Auth & User Schemas
# ---------------------------------------------------------------------------

class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=8, max_length=72)
    confirm_password: Optional[str] = Field(default=None, min_length=8, max_length=72)
    accept_terms: bool = True

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        if not _EMAIL_RE.match(v):
            raise ValueError("Enter a valid email address.")
        return v

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            raise ValueError("Password must contain at least one letter and one number.")
        return v

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return " ".join(v.strip().split())


class UserLoginRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=72)
    remember_me: bool = False

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., max_length=255)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        v = v.strip().lower()
        if not _EMAIL_RE.match(v):
            raise ValueError("Enter a valid email address.")
        return v


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


# ---------------------------------------------------------------------------
# Audio Schemas
# ---------------------------------------------------------------------------

class AudioFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    filename: str
    source: str
    duration: float
    file_size: int
    format: str
    sample_rate: Optional[int] = None
    quality_score: Optional[float] = None
    quality_label: Optional[str] = None
    created_at: datetime


# ---------------------------------------------------------------------------
# Transcription Schemas
# ---------------------------------------------------------------------------

class TranscriptionAnalyzeRequest(BaseModel):
    audio_id: str = Field(..., min_length=1)
    language: Optional[str] = Field(default=None, max_length=16)


class TranscriptionUpdateRequest(BaseModel):
    transcript: str = Field(..., max_length=20000)


class TranscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    audio_id: str
    transcript: str
    english_translation: Optional[str] = None
    language: Optional[str] = None
    confidence: Optional[float] = None
    model_name: str
    processing_time: float
    is_edited: bool
    created_at: datetime
    status: str = "completed"
    message: Optional[str] = None


# ---------------------------------------------------------------------------
# Emotion Schemas
# ---------------------------------------------------------------------------

class AudioEmotionRequest(BaseModel):
    audio_id: str = Field(..., min_length=1)
    transcription_id: Optional[str] = None


class TextEmotionRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=20000)
    transcription_id: Optional[str] = None
    language: Optional[str] = Field(default="auto", max_length=16)
    english_translation: Optional[str] = None


class HybridEmotionRequest(BaseModel):
    audio_id: Optional[str] = None
    transcription_id: Optional[str] = None
    text: Optional[str] = None
    language: Optional[str] = Field(default="auto", max_length=16)
    english_translation: Optional[str] = None


class EmotionPredictionResult(BaseModel):
    status: Literal["completed", "model_not_configured", "unavailable", "error"]
    predicted_emotion: Optional[str] = None
    confidence: Optional[float] = None
    probabilities: Dict[str, float] = Field(default_factory=dict)
    model_name: str = ""
    model_version: str = ""
    processing_time: float = 0.0
    message: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AudioEmotionResponse(EmotionPredictionResult):
    audio_id: str
    transcription_id: Optional[str] = None
    prediction_id: Optional[str] = None
    acoustic_features: Dict[str, Any] = Field(default_factory=dict)


class TextEmotionResponse(EmotionPredictionResult):
    transcription_id: Optional[str] = None
    prediction_id: Optional[str] = None
    text_stats: Dict[str, Any] = Field(default_factory=dict)
    emotional_keywords: List[Dict[str, Any]] = Field(default_factory=list)


class HybridEmotionResponse(BaseModel):
    prediction_id: Optional[str] = None
    transcription_id: Optional[str] = None
    audio_id: Optional[str] = None
    status: Literal["completed", "partial", "model_not_configured", "unavailable"]
    hybrid_emotion: Optional[str] = None
    hybrid_confidence: Optional[float] = None
    hybrid_probabilities: Dict[str, float] = Field(default_factory=dict)
    audio_result: EmotionPredictionResult
    text_result: EmotionPredictionResult
    agreement: Optional[bool] = None
    prediction_difference: Dict[str, float] = Field(default_factory=dict)
    fusion_method: str
    explanation: str
    limitations: List[str] = Field(default_factory=list)
    model_version: str = "hybrid-v1.0"
    processing_time: float = 0.0
    acoustic_features: Dict[str, Any] = Field(default_factory=dict)
    text_stats: Dict[str, Any] = Field(default_factory=dict)
    emotional_keywords: List[Dict[str, Any]] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# History & Analytics Schemas
# ---------------------------------------------------------------------------

class HistoryItemOut(BaseModel):
    id: str  # transcription_id or prediction id
    audio_id: str
    transcription_id: str
    prediction_id: Optional[str] = None
    filename: str
    source: str
    duration: float
    format: str
    transcript: str
    language: Optional[str] = None
    audio_emotion: Optional[str] = None
    text_emotion: Optional[str] = None
    hybrid_emotion: Optional[str] = None
    audio_confidence: Optional[float] = None
    text_confidence: Optional[float] = None
    hybrid_confidence: Optional[float] = None
    audio_status: Optional[str] = None
    text_status: Optional[str] = None
    hybrid_status: Optional[str] = None
    processing_time: float = 0.0
    created_at: datetime


class HistoryDetailOut(HistoryItemOut):
    probabilities: Dict[str, Any] = Field(default_factory=dict)
    acoustic_features: Dict[str, Any] = Field(default_factory=dict)
    text_analysis: Dict[str, Any] = Field(default_factory=dict)
    fusion_details: Dict[str, Any] = Field(default_factory=dict)
    model_name: str = ""
    model_version: str = ""
    transcription_confidence: Optional[float] = None
    is_edited: bool = False
    quality_score: Optional[float] = None
    quality_label: Optional[str] = None


class HistoryListResponse(BaseModel):
    items: List[HistoryItemOut]
    total: int
    page: int
    page_size: int


class DashboardAnalyticsOut(BaseModel):
    total_recordings: int
    total_analyzed_sessions: int
    most_detected_emotion: Optional[str] = None
    average_confidence: Optional[float] = None
    emotion_distribution: List[Dict[str, Any]]
    weekly_activity: List[Dict[str, Any]]
    monthly_trends: List[Dict[str, Any]]
    recent_analyses: List[HistoryItemOut]
    model_status: Dict[str, Any]


# ---------------------------------------------------------------------------
# Admin Schemas
# ---------------------------------------------------------------------------

class AdminUserRoleUpdate(BaseModel):
    role: Literal["user", "admin"]
    is_active: Optional[bool] = None


class AdminMetricsOut(BaseModel):
    total_users: int
    active_users: int
    admin_users: int
    total_audio_files: int
    total_transcriptions: int
    total_predictions: int
    total_storage_bytes: int
    emotion_breakdown: Dict[str, int]
    recent_audit_logs: List[Dict[str, Any]]
    supported_datasets: List[Dict[str, Any]]


class ModelInfoOut(BaseModel):
    id: str
    name: str
    modality: str
    status: str
    loaded: bool
    model_version: str
    metrics: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None
