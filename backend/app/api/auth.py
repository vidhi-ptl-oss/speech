"""Authentication REST endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.database.session import get_db
from app.models.entities import User
from app.schemas.schemas import (
    ForgotPasswordRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserLoginRequest,
    UserOut,
    UserRegisterRequest,
)
from app.services.audit_service import record_audit
from app.services.auth_service import (
    authenticate_user,
    refresh_access_token,
    register_user,
    revoke_token,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
_bearer_opt = HTTPBearer(auto_error=False)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, request: Request, db: Session = Depends(get_db)):
    return register_user(
        db=db,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
        confirm_password=payload.confirm_password,
        accept_terms=payload.accept_terms,
        ip_address=get_client_ip(request),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLoginRequest, request: Request, db: Session = Depends(get_db)):
    return authenticate_user(
        db=db,
        email=payload.email,
        password=payload.password,
        remember_me=payload.remember_me,
        ip_address=get_client_ip(request),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    return refresh_access_token(db, payload.refresh_token)


@router.post("/logout")
def logout(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_opt),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if credentials and credentials.credentials:
        revoke_token(db, credentials.credentials, token_type="access")
    record_audit(
        db,
        action="USER_LOGOUT",
        user_id=current_user.id,
        resource_type="user",
        resource_id=current_user.id,
        ip_address=get_client_ip(request),
    )
    return {"message": "Signed out successfully."}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    # Do not reveal whether the email exists (prevents account enumeration)
    record_audit(
        db,
        action="PASSWORD_RESET_REQUESTED",
        details=f"Reset requested for {payload.email}",
        ip_address=get_client_ip(request),
    )
    return {
        "message": (
            "If an account exists for that email address, password reset instructions have been queued. "
            "Configure an SMTP provider in production to send reset emails."
        )
    }
