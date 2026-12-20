from __future__ import annotations

import time
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_admin,
    verify_password,
)
from app.db.session import get_db
from app.models.entities import Asset, Collection, Item, ProcessingJob, Tag, User
from app.services.runtime_config import get_runtime_overrides

router = APIRouter(prefix="/api", tags=["auth"])

# Simple in-memory login rate limiter: max 10 failed attempts per username per 5 minutes
_FAILED_LOGINS: dict[str, list[float]] = {}
_RATE_WINDOW_SEC = 300.0
_MAX_ATTEMPTS = 10


class UserOut(BaseModel):
    id: str
    username: str
    display_name: str
    role: str
    is_active: bool
    created_at: datetime
    last_active_at: datetime | None = None


class AuthCredentialsIn(BaseModel):
    username: str = Field(min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=6, max_length=128)
    display_name: str = Field(default="", max_length=128)


class LoginIn(BaseModel):
    username: str
    password: str


class AdminUserCreateIn(AuthCredentialsIn):
    role: str = Field(default="member", pattern=r"^(admin|member)$")


class AdminUserPatchIn(BaseModel):
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)


def _serialize_user(u: User) -> UserOut:
    return UserOut(
        id=u.id,
        username=u.username,
        display_name=u.display_name or u.username,
        role=u.role,
        is_active=u.is_active,
        created_at=u.created_at,
        last_active_at=u.last_active_at,
    )


def _is_signup_allowed(db: Session) -> bool:
    overrides = get_runtime_overrides(db)
    return overrides.get("allow_signup", "false").lower() == "true"


@router.get("/auth/status")
def auth_status(db: Session = Depends(get_db)) -> dict:
    user_count = db.query(User).count()
    return {
        "needs_setup": user_count == 0,
        "allow_signup": _is_signup_allowed(db),
        "user_count": user_count,
    }


@router.post("/auth/setup")
def setup_first_admin(payload: AuthCredentialsIn, db: Session = Depends(get_db)) -> dict:
    if db.query(User).count() > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Admin already exists. Please sign in.",
        )

    uname = payload.username.strip().lower()
    admin = User(
        username=uname,
        display_name=payload.display_name.strip() or payload.username.strip(),
        password_hash=hash_password(payload.password),
        role="admin",
        is_active=True,
        last_active_at=datetime.now(UTC),
    )
    db.add(admin)
    db.flush()

    # Claim any pre-auth local items/collections/tags/jobs for the first Admin
    db.query(Item).filter(Item.owner_id.is_(None)).update({"owner_id": admin.id})
    db.query(Collection).filter(Collection.owner_id.is_(None)).update({"owner_id": admin.id})
    db.query(Tag).filter(Tag.owner_id.is_(None)).update({"owner_id": admin.id})
    db.query(ProcessingJob).filter(ProcessingJob.owner_id.is_(None)).update({"owner_id": admin.id})
    db.commit()
    db.refresh(admin)

    token = create_access_token(admin.id, admin.role)
    return {"access_token": token, "user": _serialize_user(admin)}


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6, max_length=128)


@router.post("/auth/login")
def login(payload: LoginIn, db: Session = Depends(get_db)) -> dict:
    uname = payload.username.strip().lower()
    now = time.monotonic()
    recent = [t for t in _FAILED_LOGINS.get(uname, []) if now - t < _RATE_WINDOW_SEC]
    _FAILED_LOGINS[uname] = recent
    if len(recent) >= _MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again in a few minutes.",
        )

    user = db.query(User).filter(User.username == uname).first()
    if not user or not verify_password(payload.password, user.password_hash):
        _FAILED_LOGINS.setdefault(uname, []).append(now)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    _FAILED_LOGINS.pop(uname, None)
    user.last_active_at = datetime.now(UTC)
    db.commit()
    token = create_access_token(user.id, user.role)
    return {"access_token": token, "user": _serialize_user(user)}


@router.post("/auth/change-password")
def change_password(
    payload: ChangePasswordIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"status": "ok"}


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register_member(payload: AuthCredentialsIn, db: Session = Depends(get_db)) -> dict:
    if db.query(User).count() == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Run /api/auth/setup first")
    if not _is_signup_allowed(db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self-signup is disabled by the instance owner.",
        )

    uname = payload.username.strip().lower()
    if db.query(User).filter(User.username == uname).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already taken")

    user = User(
        username=uname,
        display_name=payload.display_name.strip() or payload.username.strip(),
        password_hash=hash_password(payload.password),
        role="member",
        is_active=True,
        last_active_at=datetime.now(UTC),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.role)
    return {"access_token": token, "user": _serialize_user(user)}


@router.get("/auth/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return _serialize_user(current_user)


@router.post("/admin/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def admin_create_user(
    payload: AdminUserCreateIn,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserOut:
    uname = payload.username.strip().lower()
    if db.query(User).filter(User.username == uname).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already taken")
    user = User(
        username=uname,
        display_name=payload.display_name.strip() or payload.username.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@router.patch("/admin/users/{user_id}", response_model=UserOut)
def admin_patch_user(
    user_id: str,
    payload: AdminUserPatchIn,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserOut:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if payload.is_active is not None:
        if user.id == admin.id and not payload.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot disable yourself")
        user.is_active = payload.is_active
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@router.get("/admin/usage")
def admin_usage_telemetry(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Zero-content operational usage telemetry: returns counts and storage ONLY — never titles, URLs, or notes."""
    users = db.query(User).order_by(User.created_at.asc()).all()
    per_user = []
    totals = {"total_items": 0, "queued_jobs": 0, "running_jobs": 0, "completed_jobs": 0, "failed_jobs": 0, "storage_bytes": 0}

    for u in users:
        total_items = db.query(func.count(Item.id)).filter(Item.owner_id == u.id).scalar() or 0
        queued_jobs = (
            db.query(func.count(ProcessingJob.id))
            .join(Item, ProcessingJob.item_id == Item.id)
            .filter(Item.owner_id == u.id, ProcessingJob.status == "queued")
            .scalar()
            or 0
        )
        running_jobs = (
            db.query(func.count(ProcessingJob.id))
            .join(Item, ProcessingJob.item_id == Item.id)
            .filter(Item.owner_id == u.id, ProcessingJob.status == "running")
            .scalar()
            or 0
        )
        completed_jobs = (
            db.query(func.count(ProcessingJob.id))
            .join(Item, ProcessingJob.item_id == Item.id)
            .filter(Item.owner_id == u.id, ProcessingJob.status.in_(["completed", "completed_with_warnings"]))
            .scalar()
            or 0
        )
        failed_jobs = (
            db.query(func.count(ProcessingJob.id))
            .join(Item, ProcessingJob.item_id == Item.id)
            .filter(Item.owner_id == u.id, ProcessingJob.status == "failed")
            .scalar()
            or 0
        )
        storage_bytes = (
            db.query(func.coalesce(func.sum(Asset.file_size_bytes), 0))
            .join(Item, Asset.item_id == Item.id)
            .filter(Item.owner_id == u.id)
            .scalar()
            or 0
        )

        totals["total_items"] += total_items
        totals["queued_jobs"] += queued_jobs
        totals["running_jobs"] += running_jobs
        totals["completed_jobs"] += completed_jobs
        totals["failed_jobs"] += failed_jobs
        totals["storage_bytes"] += storage_bytes

        per_user.append(
            {
                "id": u.id,
                "username": u.username,
                "display_name": u.display_name or u.username,
                "role": u.role,
                "is_active": u.is_active,
                "last_active_at": u.last_active_at.isoformat() if u.last_active_at else None,
                "total_items": int(total_items),
                "queued_jobs": int(queued_jobs),
                "running_jobs": int(running_jobs),
                "completed_jobs": int(completed_jobs),
                "failed_jobs": int(failed_jobs),
                "storage_bytes": int(storage_bytes),
            }
        )

    return {"users": per_user, "totals": totals}
