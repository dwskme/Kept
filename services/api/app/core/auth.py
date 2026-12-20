from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Header, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import REPO_ROOT, settings
from app.db.session import get_db
from app.models.entities import User


def _get_signing_secret() -> bytes:
    env_secret = os.getenv("AUTH_SECRET_KEY", "").strip()
    if env_secret:
        return env_secret.encode("utf-8")
    secret_file = REPO_ROOT / "data" / ".auth_secret"
    secret_file.parent.mkdir(parents=True, exist_ok=True)
    if secret_file.exists():
        return secret_file.read_bytes().strip()
    generated = secrets.token_hex(32).encode("utf-8")
    secret_file.write_bytes(generated)
    return generated


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt${base64.b64encode(salt).decode('ascii')}${base64.b64encode(dk).decode('ascii')}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, salt_b64, dk_b64 = stored.split("$", 2)
        if algo != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(dk_b64)
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_access_token(user_id: str, role: str, expires_days: int = 30) -> str:
    payload = {
        "sub": user_id,
        "role": role,
        "exp": int((datetime.now(timezone.utc) + timedelta(days=expires_days)).timestamp()),
    }
    body = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("ascii").rstrip("=")
    sig = hmac.new(_get_signing_secret(), body.encode("ascii"), hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
    return f"{body}.{sig_b64}"


def decode_access_token(token: str) -> dict | None:
    try:
        body, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(_get_signing_secret(), body.encode("ascii"), hashlib.sha256).digest()
        actual_sig = base64.urlsafe_b64decode(sig_b64 + "=" * (-len(sig_b64) % 4))
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        padded = body + "=" * (-len(body) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
            return None
        return payload
    except Exception:
        return None


def _get_or_create_test_admin(db: Session) -> User:
    user = db.query(User).order_by(User.created_at.asc()).first()
    if user:
        return user
    admin = User(
        username="local",
        display_name="Local Owner",
        password_hash=hash_password("local-dev-only"),
        role="admin",
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


def get_current_user(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> User:
    bearer = None
    if authorization and authorization.startswith("Bearer "):
        bearer = authorization.removeprefix("Bearer ").strip()
    elif token:
        bearer = token.strip()

    if bearer:
        # Support static API_AUTH_TOKEN for headless scripts/iOS Shortcuts (acts as primary admin)
        static_tok = settings.api_auth_token.strip()
        if static_tok and static_tok != "change-me-before-remote-access" and hmac.compare_digest(bearer, static_tok):
            admin = db.query(User).filter(User.role == "admin").order_by(User.created_at.asc()).first()
            if admin and admin.is_active:
                return admin

        payload = decode_access_token(bearer)
        if payload and payload.get("sub"):
            user = db.get(User, payload["sub"])
            if user and user.is_active:
                user.last_active_at = datetime.now(timezone.utc)
                db.commit()
                return user
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session")

    # Test harness compatibility: auto-provision local admin ONLY in test env when no real setup user exists
    if settings.app_env == "test":
        user_count = db.query(User).count()
        if user_count == 0:
            return _get_or_create_test_admin(db)
        if user_count == 1:
            only_user = db.query(User).first()
            if only_user and only_user.username == "local":
                return only_user

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return current_user
