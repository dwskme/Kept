from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.models.entities import Item, ItemLink
from app.schemas.api import (
    AssetOut,
    FactCheckReport,
    ItemDetailOut,
    ItemLinkOut,
    ItemSummaryOut,
    KnowledgeCapsuleOut,
    ProcessingEventOut,
    ProcessingJobOut,
    ProvenanceEntry,
    TranscriptOut,
    TranscriptSegment,
)


def _parse_entries(raw: str) -> list[ProvenanceEntry]:
    try:
        items = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    out: list[ProvenanceEntry] = []
    for entry in items:
        if isinstance(entry, dict) and entry.get("text"):
            out.append(
                ProvenanceEntry(
                    text=str(entry["text"]),
                    provenance=entry.get("provenance", "extracted_fact"),
                    evidence_ref=entry.get("evidence_ref"),
                )
            )
        elif isinstance(entry, str) and entry.strip():
            out.append(ProvenanceEntry(text=entry.strip()))
    return out


def _pick_thumbnail_url(item: Item) -> str | None:
    for preferred in ("thumbnail", "keyframe", "image"):
        for asset in item.assets:
            if asset.asset_type == preferred:
                return f"/api/assets/{asset.id}/file"
    return None


STAGE_PROGRESS = {
    "capture": 10,
    "relay_sync": 15,
    "source_check": 30,
    "keyframes": 50,
    "transcription": 70,
    "extraction": 85,
}


def _compute_progress(item: Item) -> tuple[str | None, int]:
    status = item.processing_status
    if status in {"completed", "completed_with_warnings"}:
        return "done", 100
    if status == "failed":
        return "failed", 100
    if status == "queued":
        return "queued", 10
    # running
    latest_stage = item.events[0].stage if item.events else "source_check"
    return latest_stage, STAGE_PROGRESS.get(latest_stage, 35)


def serialize_item_summary(item: Item) -> ItemSummaryOut:
    knowledge = item.knowledge
    title = (
        (knowledge.title if knowledge and knowledge.title else None)
        or item.original_title
        or item.original_url
        or "Untitled Note"
    )
    stage, progress = _compute_progress(item)
    return ItemSummaryOut(
        id=item.id,
        platform=item.platform,
        original_url=item.original_url,
        creator_handle=item.creator_handle,
        title=title,
        summary=knowledge.summary if knowledge else "",
        category=knowledge.category if knowledge else "misc",
        subcategory=knowledge.subcategory if knowledge else None,
        extraction_depth=knowledge.extraction_depth if knowledge else "full_capsule",
        source_availability=item.source_availability,
        preservation_mode=item.preservation_mode,
        processing_status=item.processing_status,
        processing_stage=stage,
        processing_progress=progress,
        review_status=item.review_status,
        user_status=item.user_status,
        rating=item.rating,
        is_pinned_offline=item.is_pinned_offline,
        thumbnail_url=_pick_thumbnail_url(item),
        tags=[t.name for t in item.tags],
        collection_ids=[c.id for c in item.collections],
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def serialize_item_detail(db: Session, item: Item) -> ItemDetailOut:
    summary = serialize_item_summary(item)

    assets = [
        AssetOut(
            id=a.id,
            asset_type=a.asset_type,
            origin=a.origin,
            relative_path=a.relative_path,
            mime_type=a.mime_type,
            file_size_bytes=a.file_size_bytes,
            sha256_hash=a.sha256_hash,
            timestamp_sec=a.timestamp_sec,
            caption=a.caption,
            url=f"/api/assets/{a.id}/file",
            created_at=a.created_at,
        )
        for a in item.assets
    ]

    transcript_out = None
    if item.transcript:
        try:
            raw_segs = json.loads(item.transcript.segments_json or "[]")
            segments = [TranscriptSegment(**s) for s in raw_segs if isinstance(s, dict)]
        except Exception:
            segments = []
        transcript_out = TranscriptOut(
            id=item.transcript.id,
            full_text=item.transcript.full_text,
            segments=segments,
            language=item.transcript.language,
            speech_detected=item.transcript.speech_detected,
            source=item.transcript.source,
            model_used=item.transcript.model_used,
            updated_at=item.transcript.updated_at,
        )

    knowledge_out = None
    if item.knowledge:
        k = item.knowledge
        try:
            cat_fields = json.loads(k.category_fields_json or "{}")
            if not isinstance(cat_fields, dict):
                cat_fields = {}
        except json.JSONDecodeError:
            cat_fields = {}
        fact_check_out: FactCheckReport | None = None
        try:
            raw_fc = json.loads(getattr(k, "fact_checks_json", "{}") or "{}")
            if isinstance(raw_fc, dict) and raw_fc.get("status"):
                fact_check_out = FactCheckReport.model_validate(raw_fc)
        except Exception:
            fact_check_out = None
        knowledge_out = KnowledgeCapsuleOut(
            id=k.id,
            category=k.category,
            subcategory=k.subcategory,
            extraction_depth=k.extraction_depth,
            title=k.title,
            summary=k.summary,
            key_points=_parse_entries(k.key_points_json),
            steps=_parse_entries(k.steps_json),
            caveats=_parse_entries(k.caveats_json),
            missing_info=_parse_entries(k.missing_info_json),
            suggested_actions=_parse_entries(k.suggested_actions_json),
            category_fields=cat_fields,
            fact_check=fact_check_out,
            confidence=k.confidence,
            model_used=k.model_used,
            version=k.version,
            user_edited=k.user_edited,
            updated_at=k.updated_at,
        )

    raw_links = (
        db.query(ItemLink)
        .filter((ItemLink.source_item_id == item.id) | (ItemLink.target_item_id == item.id))
        .all()
    )
    links_out: list[ItemLinkOut] = []
    for lnk in raw_links:
        other_id = lnk.target_item_id if lnk.source_item_id == item.id else lnk.source_item_id
        other = db.get(Item, other_id)
        other_title = None
        if other:
            other_title = (
                (other.knowledge.title if other.knowledge and other.knowledge.title else None)
                or other.original_title
                or other.original_url
            )
        links_out.append(
            ItemLinkOut(
                id=lnk.id,
                source_item_id=lnk.source_item_id,
                target_item_id=lnk.target_item_id,
                relation_type=lnk.relation_type,
                note=lnk.note,
                target_title=other_title,
                created_at=lnk.created_at,
            )
        )

    jobs_out = [
        ProcessingJobOut(
            id=j.id,
            item_id=j.item_id,
            job_type=j.job_type,
            status=j.status,
            attempts=j.attempts,
            max_attempts=j.max_attempts,
            error_code=j.error_code,
            error_message=j.error_message,
            next_retry_at=j.next_retry_at,
            started_at=j.started_at,
            finished_at=j.finished_at,
            created_at=j.created_at,
        )
        for j in item.jobs
    ]

    events_out = []
    for e in item.events[:50]:
        try:
            meta = json.loads(e.metadata_json or "{}")
        except json.JSONDecodeError:
            meta = {}
        events_out.append(
            ProcessingEventOut(
                id=e.id,
                stage=e.stage,
                status=e.status,
                message=e.message,
                metadata=meta if isinstance(meta, dict) else {},
                created_at=e.created_at,
            )
        )

    return ItemDetailOut(
        **summary.model_dump(),
        normalized_url=item.normalized_url,
        platform_item_id=item.platform_item_id,
        original_title=item.original_title,
        original_caption=item.original_caption,
        source_availability_reason=item.source_availability_reason,
        source_last_checked_at=item.source_last_checked_at,
        import_method=item.import_method,
        personal_notes=item.personal_notes,
        assets=assets,
        transcript=transcript_out,
        knowledge=knowledge_out,
        links=links_out,
        jobs=jobs_out,
        events=events_out,
    )
