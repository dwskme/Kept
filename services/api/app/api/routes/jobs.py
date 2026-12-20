from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.auth import get_current_user, require_admin
from app.db.session import get_db
from app.models.entities import Item, ProcessingJob, User
from app.schemas.api import ProcessingJobOut
from app.services.serializers import serialize_item_summary
from app.workers.job_worker import run_one_job
from app.workers.relay_poller import sync_relay_once
from app.workers.telegram_poller import poll_telegram_once

router = APIRouter(prefix="/api", tags=["jobs"])


@router.get("/jobs", response_model=list[ProcessingJobOut])
def list_jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProcessingJobOut]:
    query = (
        db.query(ProcessingJob)
        .join(Item, ProcessingJob.item_id == Item.id)
        .filter(Item.owner_id == current_user.id)
        .order_by(ProcessingJob.created_at.desc())
    )
    if status_filter:
        query = query.filter(ProcessingJob.status == status_filter)
    jobs = query.limit(limit).all()
    return [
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
        for j in jobs
    ]


@router.get("/inbox")
def get_inbox(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return current user's items needing attention: queued/running, failed, unavailable source, or needs_review."""
    items = (
        db.query(Item)
        .options(
            joinedload(Item.knowledge),
            joinedload(Item.tags),
            joinedload(Item.collections),
            joinedload(Item.assets),
        )
        .filter(
            Item.owner_id == current_user.id,
            (
                (Item.processing_status.in_(["queued", "running", "failed", "completed_with_warnings"]))
                | (Item.review_status == "needs_review")
                | (Item.source_availability.notin_(["available", "not_checked"]))
            ),
        )
        .order_by(Item.updated_at.desc())
        .limit(100)
        .all()
    )
    return {
        "items": [serialize_item_summary(it) for it in items],
        "counts": {
            "total": len(items),
            "queued_or_running": sum(1 for i in items if i.processing_status in {"queued", "running"}),
            "failed": sum(1 for i in items if i.processing_status == "failed"),
            "needs_review": sum(1 for i in items if i.review_status == "needs_review"),
            "unavailable": sum(1 for i in items if i.source_availability not in {"available", "not_checked"}),
        },
    }


@router.post("/items/{item_id}/process", response_model=ProcessingJobOut, status_code=status.HTTP_201_CREATED)
def enqueue_item_processing(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProcessingJobOut:
    item = db.query(Item).filter(Item.id == item_id, Item.owner_id == current_user.id).first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    job = ProcessingJob(owner_id=current_user.id, item_id=item.id, job_type="full_pipeline", status="queued")
    item.processing_status = "queued"
    db.add(job)
    db.commit()
    db.refresh(job)
    return ProcessingJobOut(
        id=job.id,
        item_id=job.item_id,
        job_type=job.job_type,
        status=job.status,
        attempts=job.attempts,
        max_attempts=job.max_attempts,
        error_code=job.error_code,
        error_message=job.error_message,
        next_retry_at=job.next_retry_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
        created_at=job.created_at,
    )


@router.post("/jobs/{job_id}/retry", response_model=ProcessingJobOut)
def retry_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProcessingJobOut:
    job = (
        db.query(ProcessingJob)
        .join(Item, ProcessingJob.item_id == Item.id)
        .filter(ProcessingJob.id == job_id, Item.owner_id == current_user.id)
        .first()
    )
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    job.status = "queued"
    job.attempts = 0
    job.error_code = None
    job.error_message = None
    job.next_retry_at = None
    job.finished_at = None
    item = db.get(Item, job.item_id)
    if item:
        item.processing_status = "queued"
    db.commit()
    db.refresh(job)
    return ProcessingJobOut(
        id=job.id,
        item_id=job.item_id,
        job_type=job.job_type,
        status=job.status,
        attempts=job.attempts,
        max_attempts=job.max_attempts,
        error_code=job.error_code,
        error_message=job.error_message,
        next_retry_at=job.next_retry_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
        created_at=job.created_at,
    )


@router.post("/jobs/run-next")
def trigger_run_next(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Process one queued job synchronously (useful for dev/testing/manual flush)."""
    processed = run_one_job(db)
    return {"processed": processed}


@router.post("/relay/sync")
def trigger_relay_sync(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Pull pending captures from the configured Cloudflare Worker relay on demand."""
    ingested = sync_relay_once(db)
    return {"ingested": ingested}


@router.post("/telegram/sync")
def trigger_telegram_sync(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Poll the configured private Telegram Bot for shared links and notes."""
    ingested = poll_telegram_once(db)
    return {"ingested": ingested}
