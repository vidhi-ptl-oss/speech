"""Authentication and user lifecycle service."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    TokenError,
    create_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.entities import RevokedToken, User
from app.services.audit_service import record_audit


def register_user(
    db: Session,
    full_name: str,
    email: str,
    password: str,
    confirm_password: Optional[str] = None,
    accept_terms: bool = True,
    ip_address: Optional[str] = None,
) -> Dict:
    if not accept_terms:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You must accept the terms and conditions to register.",
        )
    if confirm_password is not None and password != confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )

    existing = db.query(User).filter(User.email == email.lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        full_name=full_name,
        email=email.lower(),
        password_hash=hash_password(password),
        role="user",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_audit(
        db,
        action="USER_REGISTERED",
        user_id=user.id,
        resource_type="user",
        resource_id=user.id,
        details=f"Registered account {user.email}",
        ip_address=ip_address,
    )
    return _issue_token_pair(user)


def authenticate_user(
    db: Session,
    email: str,
    password: str,
    remember_me: bool = False,
    ip_address: Optional[str] = None,
) -> Dict:
    user = db.query(User).filter(User.email == email.lower()).first()
    if not user or not verify_password(password, user.password_hash):
        record_audit(
            db,
            action="LOGIN_FAILED",
            user_id=user.id if user else None,
            details=f"Failed login attempt for {email.lower()}",
            ip_address=ip_address,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact an administrator.",
        )

    record_audit(
        db,
        action="USER_LOGIN",
        user_id=user.id,
        resource_type="user",
        resource_id=user.id,
        ip_address=ip_address,
    )
    return _issue_token_pair(user, remember_me=remember_me)


def refresh_access_token(db: Session, refresh_token: str) -> Dict:
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
    except TokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid refresh token: {exc}",
        ) from exc

    jti = payload["jti"]
    if db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked.",
        )

    user = db.query(User).filter(User.id == payload["sub"]).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive.",
        )

    # Rotate refresh token
    exp_dt = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    db.add(RevokedToken(jti=jti, token_type="refresh", expires_at=exp_dt))
    db.commit()

    return _issue_token_pair(user)


def revoke_token(db: Session, token: str, token_type: str = "access") -> None:
    try:
        payload = decode_token(token)
    except TokenError:
        return
    jti = payload.get("jti")
    if not jti:
        return
    if not db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
        exp_dt = datetime.fromtimestamp(payload.get("exp", 0), tz=timezone.utc)
        db.add(RevokedToken(jti=jti, token_type=token_type, expires_at=exp_dt))
        db.commit()


def _issue_token_pair(user: User, remember_me: bool = False) -> Dict:
    access_delta = timedelta(hours=2) if remember_me else None
    refresh_delta = timedelta(days=30) if remember_me else None
    access = create_token(
        subject=user.id,
        role=user.role,
        token_type="access",
        expires_delta=access_delta,
    )
    refresh = create_token(
        subject=user.id,
        role=user.role,
        token_type="refresh",
        expires_delta=refresh_delta,
    )
    return {
        "access_token": access["token"],
        "refresh_token": refresh["token"],
        "token_type": "bearer",
        "expires_in": access["expires_in"],
        "user": user,
    }


def ensure_initial_admin(db: Session, email: str, password: str, full_name: str) -> None:
    """Create the initial admin account if configured via env and not already present."""
    if not email or not password:
        return
    if db.query(User).filter(User.email == email.lower()).first():
        return
    admin = User(
        full_name=full_name or "System Administrator",
        email=email.lower(),
        password_hash=hash_password(password),
        role="admin",
        is_active=True,
    )
    db.add(admin)
    db.commit()
