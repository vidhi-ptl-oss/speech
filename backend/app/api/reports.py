"""CSV and PDF report download endpoints."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.entities import User
from app.services.analytics_service import generate_csv_report, generate_pdf_report
from app.services.audit_service import record_audit

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/csv")
def export_csv(
    emotion: Optional[str] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content = generate_csv_report(db, current_user, emotion=emotion, date_from=date_from, date_to=date_to)
    record_audit(db, action="REPORT_CSV_EXPORTED", user_id=current_user.id, details=f"emotion={emotion}")
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="voxsense-emotion-report.csv"'},
    )


@router.get("/pdf")
def export_pdf(
    emotion: Optional[str] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content = generate_pdf_report(db, current_user, emotion=emotion, date_from=date_from, date_to=date_to)
    record_audit(db, action="REPORT_PDF_EXPORTED", user_id=current_user.id, details=f"emotion={emotion}")
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="voxsense-emotion-report.pdf"'},
    )
