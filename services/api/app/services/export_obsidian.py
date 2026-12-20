from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path

import yaml
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import resolve_safe_asset_path
from app.models.entities import Item, ItemLink


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9 _-]+", "", value).strip()
    cleaned = re.sub(r"\s+", "-", cleaned)
    return cleaned[:80] or "untitled"


def _item_filename(item: Item) -> str:
    title = (item.knowledge.title if item.knowledge and item.knowledge.title else None) or item.original_title or item.id[:8]
    return f"{_slugify(title)}-{item.id[:6]}"


def _load_entries(raw: str) -> list[dict]:
    try:
        data = json.loads(raw or "[]")
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def render_item_markdown(db: Session, item: Item, asset_prefix: str = "assets") -> str:
    """Render an item as an Obsidian-compatible Markdown note with YAML frontmatter and [[wikilinks]]."""
    knowledge = item.knowledge
    title = (knowledge.title if knowledge and knowledge.title else None) or item.original_title or "Untitled Item"
    category = knowledge.category if knowledge else "misc"
    subcategory = knowledge.subcategory if knowledge else None
    tags = [t.name for t in item.tags]
    collections = [c.name for c in item.collections]

    frontmatter = {
        "id": item.id,
        "title": title,
        "platform": item.platform,
        "source_url": item.original_url,
        "creator": item.creator_handle,
        "source_availability": item.source_availability,
        "preservation_mode": item.preservation_mode,
        "category": category,
        "subcategory": subcategory,
        "extraction_depth": knowledge.extraction_depth if knowledge else "link_only",
        "review_status": item.review_status,
        "user_status": item.user_status,
        "tags": tags,
        "collections": collections,
        "created_at": item.created_at.isoformat() if item.created_at else None,
    }
    # Drop None values for cleaner YAML
    frontmatter = {k: v for k, v in frontmatter.items() if v is not None and v != []}

    lines = [
        "---",
        yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True).strip(),
        "---",
        "",
        f"# {title}",
        "",
    ]

    # Interconnected Obsidian wikilinks header
    topic_links = [f"[[Category/{category}]]"]
    if subcategory:
        topic_links.append(f"[[Category/{category}/{subcategory}]]")
    topic_links.extend(f"#{t}" for t in tags)
    lines.append("**Topics:** " + " · ".join(topic_links))
    if item.original_url:
        lines.append(f"**Source:** [{item.platform}]({item.original_url}) (`{item.source_availability}`)")
    if item.creator_handle:
        lines.append(f"**Creator:** {item.creator_handle}")
    lines.append("")

    if knowledge and knowledge.summary:
        lines.extend(["## Summary", "", knowledge.summary, ""])

    if knowledge:
        for heading, raw_json in [
            ("Key Points", knowledge.key_points_json),
            ("Steps", knowledge.steps_json),
            ("Caveats", knowledge.caveats_json),
            ("Missing / Unstated Info", knowledge.missing_info_json),
            ("Suggested Actions", knowledge.suggested_actions_json),
        ]:
            entries = _load_entries(raw_json)
            if entries:
                lines.append(f"## {heading}")
                lines.append("")
                for entry in entries:
                    text = entry.get("text", "") if isinstance(entry, dict) else str(entry)
                    prov = entry.get("provenance") if isinstance(entry, dict) else None
                    ref = entry.get("evidence_ref") if isinstance(entry, dict) else None
                    meta = []
                    if prov:
                        meta.append(prov)
                    if ref:
                        meta.append(f"ref: {ref}")
                    suffix = f" _({', '.join(meta)})_" if meta else ""
                    lines.append(f"- {text}{suffix}")
                lines.append("")

        try:
            cat_fields = json.loads(knowledge.category_fields_json or "{}")
        except json.JSONDecodeError:
            cat_fields = {}
        if cat_fields:
            lines.extend(["## Details", "", "```yaml", yaml.safe_dump(cat_fields, sort_keys=False).strip(), "```", ""])

    if item.personal_notes.strip():
        lines.extend(["## Personal Notes", "", item.personal_notes.strip(), ""])

    # Visual Evidence / Keyframes
    visual_assets = [a for a in item.assets if a.asset_type in {"thumbnail", "keyframe", "image", "generated"}]
    if visual_assets:
        lines.extend(["## Visual Evidence", ""])
        for asset in visual_assets:
            fname = Path(asset.relative_path).name
            ts = f" @ {asset.timestamp_sec:.1f}s" if asset.timestamp_sec is not None else ""
            label = f"{asset.asset_type}{ts}"
            lines.append(f"![[{asset_prefix}/{fname}|{label}]]")
        lines.append("")

    # Explicit Knowledge Graph links
    links = (
        db.query(ItemLink)
        .filter((ItemLink.source_item_id == item.id) | (ItemLink.target_item_id == item.id))
        .all()
    )
    if links:
        lines.extend(["## Connected Knowledge", ""])
        for link in links:
            other_id = link.target_item_id if link.source_item_id == item.id else link.source_item_id
            other = db.get(Item, other_id)
            if other:
                note_part = f" — {link.note}" if link.note else ""
                lines.append(f"- `{link.relation_type}` [[{_item_filename(other)}]]{note_part}")
        lines.append("")

    if item.transcript and item.transcript.full_text.strip():
        lines.extend(["## Transcript", "", item.transcript.full_text.strip(), ""])

    return "\n".join(lines).strip() + "\n"


def build_obsidian_vault_zip(db: Session, items: list[Item]) -> bytes:
    """Bundle items + category index notes + visual assets into an Obsidian-ready .zip vault."""
    buf = io.BytesIO()
    categories_map: dict[str, list[str]] = {}

    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in items:
            note_name = _item_filename(item)
            md = render_item_markdown(db, item, asset_prefix="assets")
            zf.writestr(f"Items/{note_name}.md", md)

            cat = item.knowledge.category if item.knowledge else "misc"
            categories_map.setdefault(cat, []).append(note_name)

            for asset in item.assets:
                if asset.asset_type in {"thumbnail", "keyframe", "image", "generated"}:
                    try:
                        path = resolve_safe_asset_path(settings.asset_root, asset.relative_path)
                        if path.exists() and path.is_file():
                            zf.write(path, arcname=f"assets/{path.name}")
                    except Exception:
                        continue

        # Generate MOC (Map of Content) index notes per category for Obsidian Graph View
        home_lines = ["# Kept Knowledge Library", "", "## Categories", ""]
        for cat, note_names in sorted(categories_map.items()):
            home_lines.append(f"- [[Category/{cat}]] ({len(note_names)})")
            cat_lines = [f"# {cat.title()}", "", "## Saved Items", ""]
            for n in sorted(note_names):
                cat_lines.append(f"- [[Items/{n}|{n}]]")
            zf.writestr(f"Category/{cat}.md", "\n".join(cat_lines) + "\n")
        zf.writestr("Home.md", "\n".join(home_lines) + "\n")

    return buf.getvalue()
