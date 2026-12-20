#!/usr/bin/env python3
"""
Tolerant Instagram official data export importer (JSON or ZIP).

Inspects Instagram's saved_posts.json / saved_collections.json (and tolerates schema variations),
imports URL references first without requiring video downloads, deduplicates conservatively,
and prints a complete import report (imported, duplicate, missing_url, parse_errors).

Usage:
  uv --directory services/api run python ../../scripts/import_instagram_export.py /path/to/export.zip
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

API_DIR = Path(__file__).resolve().parents[1] / "services" / "api"
sys.path.insert(0, str(API_DIR))

from app.db.fts import sync_item_fts  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.entities import Item, KnowledgeCapsule, ProcessingEvent  # noqa: E402
from app.services.url_utils import normalize_url  # noqa: E402


@dataclass
class ImportReport:
    imported: int = 0
    duplicates: int = 0
    missing_url: int = 0
    parse_errors: int = 0


def _extract_instagram_entries(payload: Any) -> list[dict[str, Any]]:
    """Tolerantly locate saved post entries across known Instagram export JSON shapes."""
    entries: list[dict[str, Any]] = []
    if isinstance(payload, dict):
        for key in ("saved_saved_media", "saved_saved_collections", "saved_posts", "items"):
            val = payload.get(key)
            if isinstance(val, list):
                entries.extend(x for x in val if isinstance(x, dict))
        if not entries:
            for val in payload.values():
                if isinstance(val, list):
                    entries.extend(x for x in val if isinstance(x, dict))
    elif isinstance(payload, list):
        entries.extend(x for x in payload if isinstance(x, dict))
    return entries


def _parse_entry(entry: dict[str, Any]) -> tuple[str | None, str | None]:
    """Return (url, title/creator_hint) from an Instagram saved item dict."""
    title = entry.get("title") or entry.get("name")
    smd = entry.get("string_map_data")
    if isinstance(smd, dict):
        for field_name in ("Saved on", "Shared By", "Link", "URL", "Media"):
            node = smd.get(field_name)
            if isinstance(node, dict) and node.get("href"):
                return str(node["href"]), title
        for node in smd.values():
            if isinstance(node, dict) and node.get("href"):
                return str(node["href"]), title
    for direct_key in ("href", "url", "link"):
        if entry.get(direct_key):
            return str(entry[direct_key]), title
    return None, title


def import_instagram_payloads(payloads: list[Any], db=None) -> ImportReport:
    report = ImportReport()
    own_session = db is None
    if own_session:
        db = SessionLocal()
    try:
        for payload in payloads:
            for entry in _extract_instagram_entries(payload):
                try:
                    url, creator_or_title = _parse_entry(entry)
                    if not url:
                        report.missing_url += 1
                        continue
                    parsed = normalize_url(url)
                    existing = None
                    if parsed.platform_item_id:
                        existing = (
                            db.query(Item)
                            .filter(Item.platform == parsed.platform, Item.platform_item_id == parsed.platform_item_id)
                            .first()
                        )
                    if not existing:
                        existing = db.query(Item).filter(Item.normalized_url == parsed.normalized_url).first()
                    if existing:
                        report.duplicates += 1
                        continue

                    item = Item(
                        platform=parsed.platform,
                        original_url=parsed.original_url,
                        normalized_url=parsed.normalized_url,
                        platform_item_id=parsed.platform_item_id,
                        creator_handle=creator_or_title if creator_or_title else None,
                        original_title=creator_or_title or parsed.original_url,
                        source_availability="not_checked",
                        import_method="export",
                        preservation_mode="knowledge_capsule",
                        processing_status="queued",
                    )
                    db.add(item)
                    db.flush()
                    db.add(
                        KnowledgeCapsule(
                            item_id=item.id,
                            category="misc",
                            title=creator_or_title or parsed.original_url,
                            summary="",
                        )
                    )
                    db.add(
                        ProcessingEvent(
                            item_id=item.id,
                            stage="import",
                            status="completed",
                            message="Imported reference from Instagram official export.",
                        )
                    )
                    db.flush()
                    sync_item_fts(db, item.id)
                    report.imported += 1
                except Exception:
                    report.parse_errors += 1
        db.commit()
    finally:
        if own_session:
            db.close()
    return report


def load_export_payloads(path: Path) -> list[Any]:
    payloads: list[Any] = []
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path, "r") as zf:
            for name in zf.namelist():
                if name.endswith(".json") and "saved" in name.lower():
                    try:
                        payloads.append(json.loads(zf.read(name).decode("utf-8")))
                    except Exception:
                        continue
    elif path.suffix.lower() == ".json":
        payloads.append(json.loads(path.read_text(encoding="utf-8")))
    return payloads


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import saved items from an Instagram data export (.zip or .json)")
    parser.add_argument("export_path", type=Path)
    args = parser.parse_args()
    payloads = load_export_payloads(args.export_path)
    rep = import_instagram_payloads(payloads)
    print(json.dumps(rep.__dict__, indent=2))
