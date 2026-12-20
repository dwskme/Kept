from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import AppSetting

ALLOWLISTED_KEYS = {
    "ai_provider",
    "ai_model",
    "stt_provider",
    "stt_model",
    "master_prompt_notes",
    "allow_signup",
    "max_video_seconds",
}


def get_runtime_overrides(db: Session) -> dict[str, str]:
    rows = db.query(AppSetting).filter(AppSetting.key.in_(ALLOWLISTED_KEYS)).all()
    return {r.key: r.value for r in rows}


def update_runtime_overrides(db: Session, updates: dict[str, str | None]) -> dict[str, str]:
    for key, val in updates.items():
        if key not in ALLOWLISTED_KEYS or val is None:
            continue
        cleaned = val.strip()
        row = db.get(AppSetting, key)
        if not cleaned:
            if row:
                db.delete(row)
        elif row:
            row.value = cleaned
        else:
            db.add(AppSetting(key=key, value=cleaned))
    db.commit()
    return get_runtime_overrides(db)


def get_effective_ai_config(db: Session | None) -> dict[str, str]:
    overrides = get_runtime_overrides(db) if db is not None else {}
    return {
        "ai_provider": overrides.get("ai_provider") or settings.ai_provider,
        "ai_model": overrides.get("ai_model") or settings.ai_model,
        "master_prompt_notes": overrides.get("master_prompt_notes", ""),
    }


def get_effective_stt_config(db: Session | None) -> dict[str, str]:
    overrides = get_runtime_overrides(db) if db is not None else {}
    return {
        "stt_provider": overrides.get("stt_provider") or settings.stt_provider,
        "stt_model": overrides.get("stt_model") or settings.stt_model,
    }


def list_available_ollama_models() -> list[dict[str, Any]]:
    base = settings.ai_base_url.rstrip("/")
    try:
        with httpx.Client(timeout=3.0) as client:
            resp = client.get(f"{base}/api/tags")
            resp.raise_for_status()
            models = resp.json().get("models", [])
            return [
                {
                    "name": str(m.get("name", "")),
                    "size_bytes": int(m.get("size", 0)),
                }
                for m in models
                if m.get("name")
            ]
    except Exception:
        return []


def get_effective_max_video_seconds(db: Session | None) -> int:
    overrides = get_runtime_overrides(db) if db is not None else {}
    raw = overrides.get("max_video_seconds")
    if raw:
        try:
            val = int(raw)
            if val > 0:
                return val
        except ValueError:
            pass
    return settings.max_video_seconds
