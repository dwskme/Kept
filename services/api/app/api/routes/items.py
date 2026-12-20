from __future__ import annotations

import hashlib
import json
import mimetypes
import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.security import resolve_safe_asset_path, verify_auth_token
from app.db.fts import search_fts_ids, sync_item_fts
from app.db.session import get_db
from app.models.entities import (
    Asset,
    Collection,
    Item,
    KnowledgeCapsule,
    ProcessingEvent,
    ProcessingJob,
    Tag,
    Transcript,
)
from app.schemas.api import (
    AssetOut,
    CaptureItemIn,
    CaptureItemResult,
    ItemDetailOut,
    ItemSummaryOut,
    ItemUpdateIn,
    TranscriptManualIn,
)
from app.services.serializers import serialize_item_detail, serialize_item_summary
from app.services.url_utils import normalize_url

router = APIRouter(prefix="/api", tags=["items"], dependencies=[Depends(verify_auth_token)])

ALLOWED_UPLOAD_PREFIXES = ("image/", "video/", "audio/", "text/plain")


def _normalize_slug(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_-]+", "_", value.strip().lower())
    return cleaned.strip("_") or "misc"


def _get_or_create_tags(db: Session, tag_names: list[str]) -> list[Tag]:
    tags: list[Tag] = []
    seen: set[str] = set()
    for raw in tag_names:
        name = _normalize_slug(raw)
        if not name or name in seen:
            continue
        seen.add(name)
        tag = db.query(Tag).filter(Tag.name == name).first()
        if not tag:
            tag = Tag(name=name)
            db.add(tag)
            db.flush()
        tags.append(tag)
    return tags


@router.post("/items", response_model=CaptureItemResult, status_code=status.HTTP_201_CREATED)
def capture_item(payload: CaptureItemIn, db: Session = Depends(get_db)) -> CaptureItemResult:
    if not payload.url and not payload.title and not payload.personal_notes.strip() and not payload.caption:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least a url, title, caption, or personal_notes.",
        )

    duplicate_of_id: str | None = None
    platform = "manual"
    original_url = None
    normalized_url = None
    platform_item_id = None
    source_availability = "available" if not payload.url else "not_checked"

    if payload.url:
        parsed = normalize_url(payload.url)
        platform = parsed.platform
        original_url = parsed.original_url
        normalized_url = parsed.normalized_url
        platform_item_id = parsed.platform_item_id

        existing = None
        if platform_item_id:
            existing = (
                db.query(Item)
                .filter(Item.platform == platform, Item.platform_item_id == platform_item_id)
                .first()
            )
        if not existing:
            existing = db.query(Item).filter(Item.normalized_url == normalized_url).first()
        if existing:
            duplicate_of_id = existing.id

    item = Item(
        platform=platform,
        original_url=original_url,
        normalized_url=normalized_url,
        platform_item_id=platform_item_id,
        original_title=payload.title,
        original_caption=payload.caption,
        source_availability=source_availability,
        import_method=payload.import_method,
        preservation_mode=payload.preservation_mode,
        processing_status="queued" if (payload.enqueue_processing and payload.url) else "completed",
        personal_notes=payload.personal_notes,
    )
    db.add(item)
    db.flush()

    capsule = KnowledgeCapsule(
        item_id=item.id,
        category=_normalize_slug(payload.category) if payload.category else "misc",
        subcategory=_normalize_slug(payload.subcategory) if payload.subcategory else None,
        extraction_depth="link_only" if payload.preservation_mode == "link_only" else "full_capsule",
        title=payload.title or (original_url or "Manual Note"),
        summary="",
    )
    db.add(capsule)

    if payload.tags:
        item.tags = _get_or_create_tags(db, payload.tags)

    if payload.collection_ids:
        cols = db.query(Collection).filter(Collection.id.in_(payload.collection_ids)).all()
        item.collections = cols

    db.add(
        ProcessingEvent(
            item_id=item.id,
            stage="capture",
            status="completed",
            message=f"Captured via {payload.import_method}" + (f" (duplicate of {duplicate_of_id})" if duplicate_of_id else ""),
        )
    )

    enqueued_job_id: str | None = None
    if payload.enqueue_processing and (payload.url or payload.caption or payload.personal_notes.strip()):
        job = ProcessingJob(item_id=item.id, job_type="full_pipeline", status="queued")
        db.add(job)
        db.flush()
        enqueued_job_id = job.id
        item.processing_status = "queued"

    db.flush()
    sync_item_fts(db, item.id)
    db.commit()
    db.refresh(item)

    return CaptureItemResult(
        item=serialize_item_detail(db, item),
        duplicate_of_id=duplicate_of_id,
        enqueued_job_id=enqueued_job_id,
    )


@router.get("/items", response_model=list[ItemSummaryOut])
def list_items(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    subcategory: str | None = Query(default=None),
    platform: str | None = Query(default=None),
    source_availability: str | None = Query(default=None),
    preservation_mode: str | None = Query(default=None),
    processing_status: str | None = Query(default=None),
    review_status: str | None = Query(default=None),
    user_status: str | None = Query(default=None),
    collection_id: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    sort: str = Query(default="newest"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[ItemSummaryOut]:
    query = db.query(Item).options(
        joinedload(Item.knowledge),
        joinedload(Item.tags),
        joinedload(Item.collections),
        joinedload(Item.assets),
    )

    fts_order: dict[str, int] | None = None
    if q and q.strip():
        matched_ids = search_fts_ids(db, q, limit=200)
        if not matched_ids:
            return []
        fts_order = {item_id: idx for idx, item_id in enumerate(matched_ids)}
        query = query.filter(Item.id.in_(matched_ids))

    if category:
        query = query.join(KnowledgeCapsule).filter(KnowledgeCapsule.category == _normalize_slug(category))
        if subcategory:
            query = query.filter(KnowledgeCapsule.subcategory == _normalize_slug(subcategory))
    elif subcategory:
        query = query.join(KnowledgeCapsule).filter(KnowledgeCapsule.subcategory == _normalize_slug(subcategory))

    if platform:
        query = query.filter(Item.platform == platform)
    if source_availability:
        query = query.filter(Item.source_availability == source_availability)
    if preservation_mode:
        query = query.filter(Item.preservation_mode == preservation_mode)
    if processing_status:
        query = query.filter(Item.processing_status == processing_status)
    if review_status:
        query = query.filter(Item.review_status == review_status)
    if user_status:
        query = query.filter(Item.user_status == user_status)
    if collection_id:
        query = query.filter(Item.collections.any(Collection.id == collection_id))
    if tag:
        query = query.filter(Item.tags.any(Tag.name == _normalize_slug(tag)))

    if sort == "updated":
        query = query.order_by(Item.updated_at.desc())
    elif sort == "rating":
        query = query.order_by(Item.rating.desc().nullslast(), Item.created_at.desc())
    else:
        query = query.order_by(Item.created_at.desc())

    items = query.offset(offset).limit(limit).all()
    if fts_order is not None and sort == "newest":
        items.sort(key=lambda it: fts_order.get(it.id, 999999))

    return [serialize_item_summary(it) for it in items]


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)) -> dict:
    rows = (
        db.query(KnowledgeCapsule.category, KnowledgeCapsule.subcategory, func.count(KnowledgeCapsule.id))
        .group_by(KnowledgeCapsule.category, KnowledgeCapsule.subcategory)
        .all()
    )
    categories: dict[str, dict] = {}
    for cat, sub, count in rows:
        entry = categories.setdefault(cat, {"name": cat, "count": 0, "subcategories": []})
        entry["count"] += count
        if sub:
            entry["subcategories"].append({"name": sub, "count": count})
    return {"categories": sorted(categories.values(), key=lambda c: (-c["count"], c["name"]))}


@router.get("/tags")
def list_tags(db: Session = Depends(get_db)) -> dict:
    tags = db.query(Tag).order_by(Tag.name).all()
    return {"tags": [{"id": t.id, "name": t.name, "count": len(t.items)} for t in tags]}


@router.get("/items/{item_id}", response_model=ItemDetailOut)
def get_item(item_id: str, db: Session = Depends(get_db)) -> ItemDetailOut:
    item = db.get(Item, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return serialize_item_detail(db, item)


@router.patch("/items/{item_id}", response_model=ItemDetailOut)
def update_item(item_id: str, payload: ItemUpdateIn, db: Session = Depends(get_db)) -> ItemDetailOut:
    item = db.get(Item, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    for field in (
        "original_title",
        "original_caption",
        "creator_handle",
        "source_availability",
        "source_availability_reason",
        "preservation_mode",
        "review_status",
        "user_status",
        "rating",
        "personal_notes",
        "is_pinned_offline",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(item, field, val)

    if payload.tags is not None:
        item.tags = _get_or_create_tags(db, payload.tags)

    if payload.collection_ids is not None:
        item.collections = db.query(Collection).filter(Collection.id.in_(payload.collection_ids)).all()

    if payload.knowledge is not None:
        k = item.knowledge
        if not k:
            k = KnowledgeCapsule(item_id=item.id)
            db.add(k)
            db.flush()
        ku = payload.knowledge
        if ku.category is not None:
            k.category = _normalize_slug(ku.category)
        if ku.subcategory is not None:
            k.subcategory = _normalize_slug(ku.subcategory) if ku.subcategory.strip() else None
        if ku.extraction_depth is not None:
            k.extraction_depth = ku.extraction_depth
        if ku.title is not None:
            k.title = ku.title
        if ku.summary is not None:
            k.summary = ku.summary
        if ku.key_points is not None:
            k.key_points_json = json.dumps([e.model_dump() for e in ku.key_points])
        if ku.steps is not None:
            k.steps_json = json.dumps([e.model_dump() for e in ku.steps])
        if ku.caveats is not None:
            k.caveats_json = json.dumps([e.model_dump() for e in ku.caveats])
        if ku.missing_info is not None:
            k.missing_info_json = json.dumps([e.model_dump() for e in ku.missing_info])
        if ku.suggested_actions is not None:
            k.suggested_actions_json = json.dumps([e.model_dump() for e in ku.suggested_actions])
        if ku.category_fields is not None:
            k.category_fields_json = json.dumps(ku.category_fields)
        k.user_edited = True

    db.flush()
    sync_item_fts(db, item.id)
    db.commit()
    db.refresh(item)
    return serialize_item_detail(db, item)


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: str, db: Session = Depends(get_db)) -> None:
    item = db.get(Item, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    # Clean up local asset files belonging solely to this item
    for asset in list(item.assets):
        try:
            path = resolve_safe_asset_path(settings.asset_root, asset.relative_path)
            if path.exists() and path.is_file():
                path.unlink()
        except Exception:
            pass
    db.delete(item)
    db.flush()
    sync_item_fts(db, item_id)
    db.commit()


@router.post("/items/{item_id}/transcript", response_model=ItemDetailOut)
def upsert_manual_transcript(
    item_id: str, payload: TranscriptManualIn, db: Session = Depends(get_db)
) -> ItemDetailOut:
    item = db.get(Item, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    if item.transcript:
        item.transcript.full_text = payload.full_text
        item.transcript.language = payload.language
        item.transcript.speech_detected = payload.speech_detected
        item.transcript.source = "manual"
    else:
        db.add(
            Transcript(
                item_id=item.id,
                full_text=payload.full_text,
                language=payload.language,
                speech_detected=payload.speech_detected,
                source="manual",
            )
        )
    db.add(
        ProcessingEvent(
            item_id=item.id,
            stage="manual_recovery",
            status="completed",
            message="User added or updated manual transcript.",
        )
    )
    db.flush()
    sync_item_fts(db, item.id)
    db.commit()
    db.refresh(item)
    return serialize_item_detail(db, item)


@router.post("/items/{item_id}/assets", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
async def upload_asset(
    item_id: str,
    file: UploadFile = File(...),
    asset_type: str = Form(default="image"),
    caption: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> AssetOut:
    item = db.get(Item, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    content_type = file.content_type or mimetypes.guess_type(file.filename or "")[0] or "application/octet-stream"
    if not content_type.startswith(ALLOWED_UPLOAD_PREFIXES):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported upload MIME type: {content_type}",
        )

    data = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Upload exceeds limit of {settings.max_upload_mb} MB",
        )

    sha256 = hashlib.sha256(data).hexdigest()
    ext = Path(file.filename or "upload.bin").suffix.lower()[:10] or ".bin"
    rel_path = f"uploads/{item.id[:8]}_{sha256[:12]}{ext}"
    settings.ensure_dirs()
    dest = resolve_safe_asset_path(settings.asset_root, rel_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)

    asset = Asset(
        item_id=item.id,
        asset_type=asset_type,
        origin="user_upload",
        relative_path=rel_path,
        mime_type=content_type,
        file_size_bytes=len(data),
        sha256_hash=sha256,
        caption=caption,
    )
    db.add(asset)
    db.add(
        ProcessingEvent(
            item_id=item.id,
            stage="upload_evidence",
            status="completed",
            message=f"Uploaded {asset_type} ({len(data)} bytes)",
        )
    )
    db.commit()
    db.refresh(asset)

    return AssetOut(
        id=asset.id,
        asset_type=asset.asset_type,
        origin=asset.origin,
        relative_path=asset.relative_path,
        mime_type=asset.mime_type,
        file_size_bytes=asset.file_size_bytes,
        sha256_hash=asset.sha256_hash,
        timestamp_sec=asset.timestamp_sec,
        caption=asset.caption,
        url=f"/api/assets/{asset.id}/file",
        created_at=asset.created_at,
    )


@router.get("/assets/{asset_id}/file")
def get_asset_file(asset_id: str, db: Session = Depends(get_db)) -> FileResponse:
    asset = db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    path = resolve_safe_asset_path(settings.asset_root, asset.relative_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset file missing on disk")
    return FileResponse(path, media_type=asset.mime_type)
