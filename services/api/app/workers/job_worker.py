from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import resolve_safe_asset_path
from app.db.fts import sync_item_fts
from app.db.session import SessionLocal
from app.models.entities import (
    Asset,
    Item,
    KnowledgeCapsule,
    ProcessingEvent,
    ProcessingJob,
    Tag,
    Transcript,
)
from app.services.ai_provider import get_ai_provider
from app.services.media_pipeline import (
    classify_fetch_error,
    extract_audio_ffmpeg,
    extract_keyframes_ffmpeg,
    inspect_source,
)
from app.services.product_verifier import verify_products
from app.services.runtime_config import get_effective_max_video_seconds
from app.services.stt_provider import get_stt_provider
from app.workers.relay_poller import sync_relay_once
from app.workers.telegram_poller import poll_telegram_once

logger = logging.getLogger("kept.worker")


def utcnow() -> datetime:
    return datetime.now(UTC)


def _log_event(db: Session, item_id: str, job_id: str, stage: str, status: str, message: str, meta: dict | None = None) -> None:
    db.add(
        ProcessingEvent(
            item_id=item_id,
            job_id=job_id,
            stage=stage,
            status=status,
            message=message,
            metadata_json=json.dumps(meta or {}),
        )
    )


def _store_local_asset(
    db: Session,
    item: Item,
    src_path: Path,
    subdir: str,
    asset_type: str,
    mime_type: str,
    origin: str = "platform",
    timestamp_sec: float | None = None,
) -> Asset:
    data = src_path.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    ext = src_path.suffix.lower() or ".bin"
    rel_path = f"{subdir}/{item.id[:8]}_{sha256[:12]}{ext}"
    dest = resolve_safe_asset_path(settings.asset_root, rel_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)

    existing = (
        db.query(Asset)
        .filter(Asset.item_id == item.id, Asset.sha256_hash == sha256, Asset.asset_type == asset_type)
        .first()
    )
    if existing:
        return existing

    asset = Asset(
        item_id=item.id,
        asset_type=asset_type,
        origin=origin,
        relative_path=rel_path,
        mime_type=mime_type,
        file_size_bytes=len(data),
        sha256_hash=sha256,
        timestamp_sec=timestamp_sec,
    )
    db.add(asset)
    db.flush()
    return asset


def recover_interrupted_jobs(db: Session) -> int:
    """Reset any jobs left in 'running' state after a crash/restart back to 'queued'."""
    stuck = db.query(ProcessingJob).filter(ProcessingJob.status == "running").all()
    for job in stuck:
        job.status = "queued"
        job.next_retry_at = None
        _log_event(db, job.item_id, job.id, "recovery", "requeued", "Recovered job after worker restart.")
    if stuck:
        db.commit()
    return len(stuck)


def claim_next_job(db: Session) -> ProcessingJob | None:
    now = utcnow()
    job = (
        db.query(ProcessingJob)
        .filter(
            ProcessingJob.status == "queued",
            (ProcessingJob.next_retry_at.is_(None)) | (ProcessingJob.next_retry_at <= now),
        )
        .order_by(ProcessingJob.created_at.asc())
        .first()
    )
    if not job:
        return None
    job.status = "running"
    job.attempts += 1
    job.started_at = now
    item = db.get(Item, job.item_id)
    if item:
        item.processing_status = "running"
    db.commit()
    db.refresh(job)
    return job


def process_job(db: Session, job: ProcessingJob) -> None:
    item = db.get(Item, job.item_id)
    if not item:
        job.status = "failed"
        job.error_code = "item_not_found"
        job.error_message = "Associated item no longer exists."
        job.finished_at = utcnow()
        db.commit()
        return

    settings.ensure_dirs()
    work_dir = settings.temp_root / f"job_{job.id[:8]}"
    warnings: list[str] = []
    article_text: str | None = None

    try:
        # Stage 1: Source inspection & permitted public fetch
        local_video_path: Path | None = None
        if item.original_url:
            _log_event(db, item.id, job.id, "source_check", "started", f"Inspecting {item.platform} URL")
            max_secs = get_effective_max_video_seconds(db)
            insp = inspect_source(
                platform=item.platform,
                url=item.original_url,
                platform_item_id=item.platform_item_id,
                preservation_mode=item.preservation_mode,
                work_dir=work_dir,
                max_video_seconds=max_secs,
            )
            item.source_availability = insp.availability
            item.source_availability_reason = insp.reason
            item.source_last_checked_at = utcnow()
            if insp.title and not item.original_title:
                item.original_title = insp.title
            if insp.caption and not item.original_caption:
                item.original_caption = insp.caption
            if insp.creator and not item.creator_handle:
                item.creator_handle = insp.creator
            article_text = insp.extracted_article_text
            local_video_path = insp.local_video_path

            if insp.local_thumbnail_path and insp.local_thumbnail_path.exists():
                _store_local_asset(db, item, insp.local_thumbnail_path, "thumbnails", "thumbnail", "image/jpeg")

            if insp.transcript_text and not item.transcript:
                db.add(
                    Transcript(
                        item_id=item.id,
                        full_text=insp.transcript_text,
                        segments_json=json.dumps(insp.transcript_segments),
                        language="en",
                        speech_detected=True,
                        source="youtube_captions",
                        model_used="youtube-transcript-api",
                    )
                )

            if insp.availability != "available":
                warnings.append(f"Source {insp.availability}: {insp.reason or 'unavailable'}")
                _log_event(db, item.id, job.id, "source_check", "warning", f"Source {insp.availability}")
            else:
                _log_event(db, item.id, job.id, "source_check", "completed", "Source metadata retrieved")

        # Also check if user uploaded a video/audio asset for manual recovery
        if not local_video_path:
            for asset in item.assets:
                if asset.asset_type in {"video", "audio"}:
                    cand = resolve_safe_asset_path(settings.asset_root, asset.relative_path)
                    if cand.exists():
                        local_video_path = cand
                        break

        # Stage 2: Media evidence (FFmpeg keyframes + audio + STT)
        if local_video_path and local_video_path.exists():
            if item.preservation_mode == "offline_archive":
                _store_local_asset(db, item, local_video_path, "originals", "video", "video/mp4")

            if item.preservation_mode != "link_only":
                has_thumbnail = any(a.asset_type in {"thumbnail", "image"} for a in item.assets)
                need_keyframes = item.preservation_mode in {"visual_snapshot", "offline_archive"} or not has_thumbnail
                if need_keyframes:
                    max_frames = None if item.preservation_mode in {"visual_snapshot", "offline_archive"} else 3
                    frames = extract_keyframes_ffmpeg(local_video_path, work_dir / "frames", max_frames=max_frames)
                    for fpath, ts in frames:
                        _store_local_asset(
                            db, item, fpath, "keyframes", "keyframe", "image/jpeg", timestamp_sec=ts
                        )
                    if frames:
                        _log_event(db, item.id, job.id, "keyframes", "completed", f"Extracted {len(frames)} keyframes")
                else:
                    _log_event(db, item.id, job.id, "keyframes", "skipped", "Reused cover thumbnail (saved storage)")

                # Transcribe audio if no transcript yet
                if not item.transcript:
                    wav_path = extract_audio_ffmpeg(local_video_path, work_dir / "audio.wav")
                    if wav_path:
                        stt = get_stt_provider(db)
                        stt_res = stt.transcribe(wav_path)
                        db.add(
                            Transcript(
                                item_id=item.id,
                                full_text=stt_res.full_text,
                                segments_json=json.dumps(stt_res.segments),
                                language=stt_res.language,
                                speech_detected=stt_res.speech_detected,
                                source="stt",
                                model_used=stt_res.model_used,
                            )
                        )
                        _log_event(
                            db,
                            item.id,
                            job.id,
                            "transcription",
                            "completed",
                            "Speech transcribed" if stt_res.speech_detected else "No speech detected (visual/music-only clip)",
                        )
                    else:
                        _log_event(db, item.id, job.id, "transcription", "skipped", "No audio stream detected")

        db.flush()
        db.refresh(item)

        # Stage 3: Pluggable AI Knowledge Extraction (NEVER overwrite user-edited capsules!)
        if item.preservation_mode != "link_only":
            if item.knowledge and item.knowledge.user_edited:
                _log_event(
                    db,
                    item.id,
                    job.id,
                    "extraction",
                    "skipped",
                    "Preserved user-edited knowledge capsule (not overwritten).",
                )
            else:
                ai = get_ai_provider(db)
                image_paths: list[Path] = []
                for asset in item.assets:
                    if asset.asset_type in {"keyframe", "image", "thumbnail"}:
                        p = resolve_safe_asset_path(settings.asset_root, asset.relative_path)
                        if p.exists():
                            image_paths.append(p)

                extracted = ai.extract(
                    title=item.original_title,
                    caption=item.original_caption,
                    transcript=item.transcript.full_text if item.transcript else None,
                    article_text=article_text,
                    personal_notes=item.personal_notes,
                    platform=item.platform,
                    image_paths=image_paths,
                )

                capsule = item.knowledge
                if not capsule:
                    capsule = KnowledgeCapsule(item_id=item.id)
                    db.add(capsule)

                capsule.category = extracted.category
                capsule.subcategory = extracted.subcategory
                capsule.extraction_depth = extracted.extraction_depth
                capsule.title = extracted.title
                capsule.summary = extracted.summary
                capsule.key_points_json = json.dumps([e.model_dump() for e in extracted.key_points])
                capsule.steps_json = json.dumps([e.model_dump() for e in extracted.steps])
                capsule.caveats_json = json.dumps([e.model_dump() for e in extracted.caveats])
                capsule.missing_info_json = json.dumps([e.model_dump() for e in extracted.missing_info])
                capsule.suggested_actions_json = json.dumps([e.model_dump() for e in extracted.suggested_actions])
                cat_fields = dict(extracted.category_fields or {})
                if extracted.mentioned_products:
                    raw_products = [p.model_dump() for p in extracted.mentioned_products]
                    if settings.app_env != "test":
                        source_blob = "\n".join(x for x in (item.original_caption, item.personal_notes) if x)
                        cat_fields["mentioned_products"] = verify_products(raw_products, source_blob)
                    else:
                        cat_fields["mentioned_products"] = raw_products

                capsule.category_fields_json = json.dumps(cat_fields)
                capsule.confidence = extracted.confidence
                capsule.model_used = ai.model_name
                capsule.version = (capsule.version or 0) + 1

                # Merge at most 5 AI-suggested tags without removing existing user tags
                existing_tag_names = {t.name for t in item.tags}
                for tag_name in extracted.tags[:5]:
                    clean = tag_name.strip().lower().replace(" ", "_")
                    if clean and clean not in existing_tag_names:
                        tag = db.query(Tag).filter(Tag.name == clean).first()
                        if not tag:
                            tag = Tag(name=clean)
                            db.add(tag)
                            db.flush()
                        item.tags.append(tag)
                        existing_tag_names.add(clean)

                if extracted.needs_review or warnings:
                    item.review_status = "needs_review"

                _log_event(
                    db,
                    item.id,
                    job.id,
                    "extraction",
                    "completed",
                    f"Extracted ({extracted.extraction_depth}) into {extracted.category}"
                    + (f"/{extracted.subcategory}" if extracted.subcategory else ""),
                    {"model": ai.model_name, "confidence": extracted.confidence},
                )

        db.flush()
        sync_item_fts(db, item.id)

        job.status = "completed_with_warnings" if warnings else "completed"
        job.error_message = "; ".join(warnings) if warnings else None
        job.finished_at = utcnow()
        item.processing_status = job.status
        db.commit()

    except Exception as exc:
        err_str = str(exc)[:500]
        err_code, is_transient = classify_fetch_error(err_str)
        logger.exception("Job %s failed: %s", job.id, err_str)

        if is_transient and job.attempts < job.max_attempts:
            backoff_sec = 30 * (2 ** (job.attempts - 1))
            job.status = "queued"
            job.next_retry_at = utcnow() + timedelta(seconds=backoff_sec)
            job.error_code = err_code
            job.error_message = f"Retry scheduled in {backoff_sec}s: {err_str}"
            item.processing_status = "queued"
            _log_event(db, item.id, job.id, "retry", "requeued", job.error_message)
        else:
            job.status = "failed"
            job.error_code = err_code
            job.error_message = err_str
            job.finished_at = utcnow()
            item.processing_status = "failed"
            _log_event(db, item.id, job.id, "error", "failed", err_str)
        db.commit()
    finally:
        if work_dir.exists():
            shutil.rmtree(work_dir, ignore_errors=True)


def run_one_job(db: Session) -> bool:
    """Claim and run a single queued job synchronously (great for tests and CLI)."""
    job = claim_next_job(db)
    if not job:
        return False
    process_job(db, job)
    return True


async def worker_loop(stop_event: asyncio.Event, poll_interval: float = 0.8) -> None:
    """Lightweight background worker loop running inside FastAPI lifespan."""
    with SessionLocal() as db:
        recover_interrupted_jobs(db)

    ticks = 0
    while not stop_event.is_set():
        did_work = False
        try:
            if ticks % 15 == 0 and settings.capture_relay_url:
                with SessionLocal() as db:
                    await asyncio.to_thread(sync_relay_once, db)
            if ticks % 5 == 0 and settings.telegram_bot_token:
                with SessionLocal() as db:
                    await asyncio.to_thread(poll_telegram_once, db)
            ticks += 1

            with SessionLocal() as db:
                job = claim_next_job(db)
                if job:
                    did_work = True
                    await asyncio.to_thread(process_job, db, job)
        except Exception:
            logger.exception("Worker loop error")
        if not did_work:
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=poll_interval)
            except TimeoutError:
                pass
