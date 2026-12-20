from __future__ import annotations

import logging
import re
from pathlib import Path
import httpx
from sqlalchemy.orm import Session

from app.api.routes.items import capture_or_merge_item
from app.core.config import settings
from app.models.entities import User
from app.schemas.api import CaptureItemIn

logger = logging.getLogger("kept.telegram")

URL_RE = re.compile(r"https?://[^\s<>\"']+")
TAG_RE = re.compile(r"(?:^|\s)#([A-Za-z0-9_]{2,40})")


def _read_offset(path: Path) -> int:
    try:
        if path.exists():
            return int(path.read_text().strip())
    except Exception:
        pass
    return 0


def _write_offset(path: Path, offset: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(str(offset))


def poll_telegram_once(
    db: Session,
    bot_token: str | None = None,
    allowed_chat_id: str | None = None,
) -> int:
    """Poll Telegram Bot getUpdates, ingest authorized URLs/notes, and reply."""
    token = (bot_token if bot_token is not None else settings.telegram_bot_token).strip()
    if not token:
        return 0
    allowed = (allowed_chat_id if allowed_chat_id is not None else settings.telegram_allowed_chat_id).strip()

    offset_file = settings.temp_root / "telegram_offset.txt"
    offset = _read_offset(offset_file)
    api_base = f"https://api.telegram.org/bot{token}"

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(f"{api_base}/getUpdates", params={"offset": offset, "timeout": 1})
            resp.raise_for_status()
            updates = resp.json().get("result", [])
    except Exception as exc:
        logger.warning("Telegram poll failed: %s", exc)
        return 0

    admin = db.query(User).filter(User.role == "admin").order_by(User.created_at.asc()).first()
    owner_id = admin.id if admin else None

    ingested = 0
    max_update_id = offset - 1

    for upd in updates:
        if not isinstance(upd, dict):
            continue
        upd_id = int(upd.get("update_id", 0))
        if upd_id > max_update_id:
            max_update_id = upd_id

        msg = upd.get("message") or upd.get("edited_message")
        if not isinstance(msg, dict):
            continue
        chat_id = str(msg.get("chat", {}).get("id", "")).strip()
        if allowed and chat_id != allowed:
            continue

        raw_text = (msg.get("text") or msg.get("caption") or "").strip()
        if not raw_text:
            continue

        urls = URL_RE.findall(raw_text)
        url = urls[0] if urls else None
        tags = TAG_RE.findall(raw_text)
        notes = URL_RE.sub("", raw_text)
        notes = TAG_RE.sub("", notes).strip()

        if not url and not notes:
            continue

        result = capture_or_merge_item(
            db,
            CaptureItemIn(
                url=url,
                personal_notes=notes,
                tags=tags,
                import_method="telegram",
                enqueue_processing=True,
            ),
            owner_id=owner_id,
        )
        ingested += 1

        reply = (
            "Already in your Kept library — merged any new notes/tags."
            if result.already_exists
            else "Saved to Kept! Queued for processing."
        )
        if chat_id:
            try:
                with httpx.Client(timeout=10.0) as client:
                    client.post(f"{api_base}/sendMessage", json={"chat_id": chat_id, "text": reply})
            except Exception as exc:
                logger.warning("Telegram reply failed: %s", exc)

    if max_update_id >= offset:
        _write_offset(offset_file, max_update_id + 1)

    return ingested
