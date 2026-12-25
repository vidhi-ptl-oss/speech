"""Dashboard analytics, emotion distribution, and trend endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.entities import User
from app.schemas.schemas import DashboardAnalyticsOut
from app.services.analytics_service import get_dashboard_analytics

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/dashboard", response_model=DashboardAnalyticsOut)
def dashboard(
    days: int = Query(default=30, ge=0, le=3650),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_dashboard_analytics(db, current_user, days=days)


@router.get("/emotions")
def emotions(
    days: int = Query(default=30, ge=0, le=3650),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = get_dashboard_analytics(db, current_user, days=days)
    return {
        "emotion_distribution": data["emotion_distribution"],
        "most_detected_emotion": data["most_detected_emotion"],
        "average_confidence": data["average_confidence"],
    }


@router.get("/trends")
def trends(
    days: int = Query(default=90, ge=0, le=3650),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = get_dashboard_analytics(db, current_user, days=days)
    return {
        "weekly_activity": data["weekly_activity"],
        "monthly_trends": data["monthly_trends"],
    }
