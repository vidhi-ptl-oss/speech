"""Initial database schema for VoxSense AI.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-25
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="user"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"])

    op.create_table(
        "audio_files",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("file_path", sa.String(512), nullable=False),
        sa.Column("source", sa.String(30), nullable=False, server_default="upload"),
        sa.Column("duration", sa.Float(), nullable=False, server_default="0"),
        sa.Column("file_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("format", sa.String(20), nullable=False),
        sa.Column("sample_rate", sa.Integer(), nullable=True),
        sa.Column("quality_score", sa.Float(), nullable=True),
        sa.Column("quality_label", sa.String(40), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audio_files_user_id", "audio_files", ["user_id"])
    op.create_index("ix_audio_files_user_created", "audio_files", ["user_id", "created_at"])

    op.create_table(
        "transcriptions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("audio_id", sa.String(36), sa.ForeignKey("audio_files.id", ondelete="CASCADE"), nullable=False),
        sa.Column("transcript", sa.Text(), nullable=False, server_default=""),
        sa.Column("language", sa.String(32), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("model_name", sa.String(120), nullable=False),
        sa.Column("processing_time", sa.Float(), nullable=False, server_default="0"),
        sa.Column("is_edited", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_transcriptions_audio_id", "transcriptions", ["audio_id"])
    op.create_index("ix_transcriptions_audio_created", "transcriptions", ["audio_id", "created_at"])

    op.create_table(
        "emotion_predictions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("transcription_id", sa.String(36), sa.ForeignKey("transcriptions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("audio_emotion", sa.String(30), nullable=True),
        sa.Column("text_emotion", sa.String(30), nullable=True),
        sa.Column("hybrid_emotion", sa.String(30), nullable=True),
        sa.Column("audio_confidence", sa.Float(), nullable=True),
        sa.Column("text_confidence", sa.Float(), nullable=True),
        sa.Column("hybrid_confidence", sa.Float(), nullable=True),
        sa.Column("audio_status", sa.String(40), nullable=False, server_default="pending"),
        sa.Column("text_status", sa.String(40), nullable=False, server_default="pending"),
        sa.Column("hybrid_status", sa.String(40), nullable=False, server_default="pending"),
        sa.Column("probability_json", sa.JSON(), nullable=False),
        sa.Column("acoustic_features_json", sa.JSON(), nullable=False),
        sa.Column("text_analysis_json", sa.JSON(), nullable=False),
        sa.Column("fusion_details_json", sa.JSON(), nullable=False),
        sa.Column("model_version", sa.String(120), nullable=False, server_default="v1.0"),
        sa.Column("processing_time", sa.Float(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_emotion_predictions_transcription_id", "emotion_predictions", ["transcription_id"])
    op.create_index("ix_emotion_predictions_tx_created", "emotion_predictions", ["transcription_id", "created_at"])
    op.create_index("ix_emotion_predictions_hybrid", "emotion_predictions", ["hybrid_emotion"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(120), nullable=False),
        sa.Column("resource_type", sa.String(60), nullable=True),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_timestamp", "audit_logs", ["timestamp"])
    op.create_index("ix_audit_logs_user_ts", "audit_logs", ["user_id", "timestamp"])

    op.create_table(
        "revoked_tokens",
        sa.Column("jti", sa.String(64), primary_key=True),
        sa.Column("token_type", sa.String(20), nullable=False, server_default="access"),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("revoked_tokens")
    op.drop_table("audit_logs")
    op.drop_table("emotion_predictions")
    op.drop_table("transcriptions")
    op.drop_table("audio_files")
    op.drop_table("users")
