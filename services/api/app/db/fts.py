from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.models.entities import Item

FTS_DDL = """
CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
    item_id UNINDEXED,
    title,
    summary,
    original_title,
    original_caption,
    transcript_text,
    knowledge_text,
    personal_notes,
    tags_text,
    category,
    subcategory,
    tokenize='porter unicode61'
);
"""


def ensure_fts_table(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(text(FTS_DDL))


def _flatten_entries(raw_json: str) -> str:
    try:
        entries = json.loads(raw_json or "[]")
    except json.JSONDecodeError:
        return ""
    parts: list[str] = []
    for entry in entries:
        if isinstance(entry, dict) and entry.get("text"):
            parts.append(str(entry["text"]))
        elif isinstance(entry, str):
            parts.append(entry)
    return " ".join(parts)


def sync_item_fts(db: Session, item_id: str) -> None:
    """Re-index a single item in SQLite FTS5."""
    item = db.get(Item, item_id)
    db.execute(text("DELETE FROM items_fts WHERE item_id = :item_id"), {"item_id": item_id})
    if item is None:
        return

    knowledge = item.knowledge
    transcript = item.transcript
    tags_text = " ".join(t.name for t in item.tags)

    knowledge_parts = []
    if knowledge:
        knowledge_parts.extend(
            [
                _flatten_entries(knowledge.key_points_json),
                _flatten_entries(knowledge.steps_json),
                _flatten_entries(knowledge.caveats_json),
                _flatten_entries(knowledge.missing_info_json),
                _flatten_entries(knowledge.suggested_actions_json),
                knowledge.category_fields_json or "",
            ]
        )

    db.execute(
        text(
            """
            INSERT INTO items_fts (
                item_id, title, summary, original_title, original_caption,
                transcript_text, knowledge_text, personal_notes, tags_text,
                category, subcategory
            ) VALUES (
                :item_id, :title, :summary, :original_title, :original_caption,
                :transcript_text, :knowledge_text, :personal_notes, :tags_text,
                :category, :subcategory
            )
            """
        ),
        {
            "item_id": item.id,
            "title": (knowledge.title if knowledge else "") or item.original_title or "",
            "summary": knowledge.summary if knowledge else "",
            "original_title": item.original_title or "",
            "original_caption": item.original_caption or "",
            "transcript_text": transcript.full_text if transcript else "",
            "knowledge_text": " ".join(p for p in knowledge_parts if p),
            "personal_notes": item.personal_notes or "",
            "tags_text": tags_text,
            "category": knowledge.category if knowledge else "misc",
            "subcategory": (knowledge.subcategory or "") if knowledge else "",
        },
    )


def search_fts_ids(db: Session, query: str, limit: int = 100) -> list[str]:
    """Return matching item_ids ordered by BM25 relevance."""
    cleaned = query.strip()
    if not cleaned:
        return []
    # Escape FTS5 special characters by quoting each token and adding prefix wildcard
    tokens = [tok.replace('"', "") for tok in cleaned.split() if tok.replace('"', "")]
    if not tokens:
        return []
    fts_query = " ".join(f'"{t}"*' for t in tokens)
    rows = db.execute(
        text(
            """
            SELECT item_id
            FROM items_fts
            WHERE items_fts MATCH :q
            ORDER BY bm25(items_fts)
            LIMIT :limit
            """
        ),
        {"q": fts_query, "limit": limit},
    ).fetchall()
    return [row[0] for row in rows]
