#!/usr/bin/env python3
"""
Tolerant TikTok official data export importer (JSON or ZIP or TXT).

Inspects user_data_tiktok.json / Favorite Videos.txt / VideoList structures,
imports URL references first, deduplicates conservatively, and reports totals.

Usage:
  uv --directory services/api run python ../../scripts/import_tiktok_export.py /path/to/tiktok_export.zip
"""
from __future__ import annotations

import argparse
import json
import re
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


URL_REGEX = re.compile(r"https?://[^\s\"']+")


def _extract_tiktok_urls(payload: Any) -> list[str]:
    urls: list[str] = []
    if isinstance(payload, str):
        return URL_REGEX.findall(payload)
    if isinstance(payload, dict):
        fav = payload.get("Activity", {}).get("Favorite Videos", {}).get("FavoriteVideoList")
        if isinstance(fav, list):
            for row in fav:
                if isinstance(row, dict) and (row.get("Link") or row.get("link")):
                    urls.append(str(row.get("Link") or row.get("link")))
        if not urls:
            for val in payload.values():
                urls.extend(_extract_tiktok_urls(val))
    elif isinstance(payload, list):
        for item in payload:
            if isinstance(item, dict) and (item.get("Link") or item.get("link") or item.get("url")):
                urls.append(str(item.get("Link") or item.get("link") or item.get("url")))
            else:
                urls.extend(_extract_tiktok_urls(item))
    return [u for u in urls if "tiktok.com" in u.lower()]


def import_tiktok_payloads(payloads: list[Any], db=None) -> ImportReport:
    report = ImportReport()
    own_session = db is None
    if own_session:
        db = SessionLocal()
    try:
        for payload in payloads:
            for raw_url in _extract_tiktok_urls(payload):
                try:
                    parsed = normalize_url(raw_url)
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
                        original_title=parsed.original_url,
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
                            title=parsed.original_url,
                            summary="",
                        )
                    )
                    db.add(
                        ProcessingEvent(
                            item_id=item.id,
                            stage="import",
                            status="completed",
                            message="Imported reference from TikTok official export.",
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


def load_tiktok_payloads(path: Path) -> list[Any]:
    payloads: list[Any] = []
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path, "r") as zf:
            for name in zf.namelist():
                if name.endswith(".json"):
                    try:
                        payloads.append(json.loads(zf.read(name).decode("utf-8")))
                    except Exception:
                        continue
                elif name.endswith(".txt") and "favorite" in name.lower():
                    payloads.append(zf.read(name).decode("utf-8", errors="ignore"))
    elif path.suffix.lower() == ".json":
        payloads.append(json.loads(path.read_text(encoding="utf-8")))
    else:
        payloads.append(path.read_text(encoding="utf-8", errors="ignore"))
    return payloads


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import saved videos from a TikTok data export (.zip, .json, or .txt)")
    parser.add_argument("export_path", type=Path)
    args = parser.parse_args()
    payloads = load_tiktok_payloads(args.export_path)
    rep = import_tiktok_payloads(payloads)
    print(json.dumps(rep.__dict__, indent=2))
