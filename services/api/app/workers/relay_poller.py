from __future__ import annotations

import logging
import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.fts import sync_item_fts
from app.models.entities import Item, KnowledgeCapsule, ProcessingEvent, ProcessingJob, Tag
from app.services.url_utils import normalize_url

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

    ingested = 0
    for entry in pending:
        if not isinstance(entry, dict):
            continue
        relay_id = str(entry.get("id", "")).strip()
        raw_url = (entry.get("url") or "").strip() or None
        title = (entry.get("title") or "").strip() or None
        notes = (entry.get("notes") or "").strip()
        raw_tags = entry.get("tags") or []

        if not raw_url and not title and not notes:
            continue

        platform = "manual"
        normalized_url = None
        platform_item_id = None
        if raw_url:
            parsed = normalize_url(raw_url)
            platform = parsed.platform
            normalized_url = parsed.normalized_url
            platform_item_id = parsed.platform_item_id

        item = Item(
            platform=platform,
            original_url=raw_url,
            normalized_url=normalized_url,
            platform_item_id=platform_item_id,
            original_title=title or raw_url,
            source_availability="not_checked" if raw_url else "available",
            import_method="relay",
            preservation_mode="knowledge_capsule",
            processing_status="queued",
            personal_notes=notes,
        )
        db.add(item)
        db.flush()

        db.add(
            KnowledgeCapsule(
                item_id=item.id,
                category="misc",
                title=title or raw_url or "Relayed Note",
                summary="",
            )
        )

        for tag_raw in raw_tags:
            tname = str(tag_raw).strip().lower().replace(" ", "_")
            if not tname:
                continue
            tag = db.query(Tag).filter(Tag.name == tname).first()
            if not tag:
                tag = Tag(name=tname)
                db.add(tag)
                db.flush()
            item.tags.append(tag)

        db.add(
            ProcessingEvent(
                item_id=item.id,
                stage="relay_sync",
                status="completed",
                message=f"Ingested from capture relay ({relay_id or 'unknown'}).",
            )
        )
        db.add(ProcessingJob(item_id=item.id, job_type="full_pipeline", status="queued"))
        db.flush()
        sync_item_fts(db, item.id)
        db.commit()

        if relay_id:
            try:
                with httpx.Client(timeout=10.0) as client:
                    client.delete(f"{base_url}/pending/{relay_id}", headers=headers)
            except Exception as exc:
                logger.warning("Failed to acknowledge relay item %s: %s", relay_id, exc)

        ingested += 1

    return ingested
