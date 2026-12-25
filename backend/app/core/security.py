"""Password hashing (bcrypt) and JWT token management (access + refresh)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import bcrypt

from app.core.config import get_settings

try:
    import jwt as _pyjwt  # type: ignore

    _HAS_PYJWT = True
except ImportError:
    _pyjwt = None
    _HAS_PYJWT = False


class TokenError(ValueError):
    """Raised when a JWT token is malformed, invalid, or expired."""


def hash_password(plain_password: str) -> str:
    """Hash a password using bcrypt with a per-password salt."""
    password_bytes = plain_password.encode("utf-8")
    # bcrypt truncates at 72 bytes; reject overly long passwords upstream in validation
    hashed = bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds=12))
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def _encode_hs256_stdlib(payload: Dict[str, Any], secret: str) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def _decode_hs256_stdlib(token: str, secret: str) -> Dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise TokenError("Malformed JWT token.")
    header_b64, payload_b64, sig_b64 = parts
    try:
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
    except Exception as exc:
        raise TokenError("Invalid JWT header.") from exc
    if header.get("alg") != "HS256":
        raise TokenError("Unsupported JWT algorithm.")
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        provided_sig = _b64url_decode(sig_b64)
    except Exception as exc:
        raise TokenError("Invalid JWT signature encoding.") from exc
    if not hmac.compare_digest(expected_sig, provided_sig):
        raise TokenError("Invalid JWT signature.")
    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise TokenError("Invalid JWT payload.") from exc
    exp = payload.get("exp")
    if exp is not None:
        now_ts = int(datetime.now(timezone.utc).timestamp())
        if int(exp) < now_ts:
            raise TokenError("JWT token has expired.")
    return payload


def create_token(
    subject: str,
    role: str,
    token_type: str = "access",
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Create a signed JWT token and return its string plus metadata."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    if expires_delta is None:
        if token_type == "refresh":
            expires_delta = timedelta(days=settings.refresh_token_expire_days)
        else:
            expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    expire = now + expires_delta
    jti = str(uuid.uuid4())
    payload: Dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "type": token_type,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)

    if _HAS_PYJWT:
        token = _pyjwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    else:
        token = _encode_hs256_stdlib(payload, settings.secret_key)

    return {
        "token": token,
        "jti": jti,
        "expires_at": expire,
        "expires_in": int(expires_delta.total_seconds()),
    }


def decode_token(token: str, expected_type: Optional[str] = None) -> Dict[str, Any]:
    """Verify and decode a JWT token."""
    settings = get_settings()
    if _HAS_PYJWT:
        try:
            payload = _pyjwt.decode(
                token,
                settings.secret_key,
                algorithms=[settings.jwt_algorithm],
            )
        except Exception as exc:
            raise TokenError(str(exc) or "Invalid or expired token.") from exc
    else:
        payload = _decode_hs256_stdlib(token, settings.secret_key)

    if expected_type and payload.get("type") != expected_type:
        raise TokenError(f"Invalid token type; expected '{expected_type}'.")
    if not payload.get("sub") or not payload.get("jti"):
        raise TokenError("JWT missing required claims.")
    return payload
