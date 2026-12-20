from __future__ import annotations

import logging

import httpx
from sqlalchemy.orm import Session

from app.api.routes.items import capture_or_merge_item
from app.core.config import settings
from app.models.entities import User
from app.schemas.api import CaptureItemIn

logger = logging.getLogger("kept.relay")


def sync_relay_once(
    db: Session,
    relay_url: str | None = None,
    relay_token: str | None = None,
) -> int:
    """Pull pending captures from the Cloudflare Worker relay and acknowledge them."""
    base_url = (relay_url if relay_url is not None else settings.capture_relay_url).strip().rstrip("/")
    token = (relay_token if relay_token is not None else settings.capture_relay_token).strip()
    if not base_url:
        return 0

    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(f"{base_url}/pending", headers=headers)
            resp.raise_for_status()
            pending = resp.json().get("items", [])
    except Exception as exc:
        logger.warning("Relay poll failed: %s", exc)
        return 0

    admin = db.query(User).filter(User.role == "admin").order_by(User.created_at.asc()).first()
    owner_id = admin.id if admin else None

    ingested = 0
    for entry in pending:
        if not isinstance(entry, dict):
            continue
        relay_id = str(entry.get("id", "")).strip()
        raw_url = (entry.get("url") or "").strip() or None
        title = (entry.get("title") or "").strip() or None
        notes = (entry.get("notes") or "").strip()
        raw_tags = [str(t).strip() for t in (entry.get("tags") or []) if str(t).strip()]

        if not raw_url and not title and not notes:
            continue

        capture_or_merge_item(
            db,
            CaptureItemIn(
                url=raw_url,
                title=title,
                personal_notes=notes,
                tags=raw_tags,
                import_method="relay",
                enqueue_processing=True,
            ),
            owner_id=owner_id,
        )

        if relay_id:
            try:
                with httpx.Client(timeout=10.0) as client:
                    client.delete(f"{base_url}/pending/{relay_id}", headers=headers)
            except Exception as exc:
                logger.warning("Failed to acknowledge relay item %s: %s", relay_id, exc)

        ingested += 1

    return ingested
