from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api.routes import collections, export, graph, items, jobs
from app.core.config import REPO_ROOT, settings
from app.db.base import Base
from app.db.fts import ensure_fts_table
from app.db.session import engine
from app.workers.job_worker import worker_loop
import app.models  # noqa: F401


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    Base.metadata.create_all(bind=engine)
    ensure_fts_table(engine)

    stop_event = asyncio.Event()
    worker_task: asyncio.Task | None = None
    if settings.app_env != "test":
        worker_task = asyncio.create_task(worker_loop(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        if worker_task:
            worker_task.cancel()
            try:
                await worker_task
            except asyncio.CancelledError:
                pass


app = FastAPI(
    title="Kept API",
    version="0.1.0",
    description="Local-first Personal Knowledge Library API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "env": settings.app_env,
        "ai_provider": settings.ai_provider,
        "ai_model": settings.ai_model,
        "stt_provider": settings.stt_provider,
        "stt_model": settings.stt_model,
    }


@app.get("/api/settings")
def get_runtime_settings() -> dict:
    asset_bytes = 0
    if settings.asset_root.exists():
        for p in settings.asset_root.rglob("*"):
            if p.is_file():
                asset_bytes += p.stat().st_size
    return {
        "app_env": settings.app_env,
        "ai_provider": settings.ai_provider,
        "ai_model": settings.ai_model,
        "stt_provider": settings.stt_provider,
        "stt_model": settings.stt_model,
        "max_frames_per_item": settings.max_frames_per_item,
        "max_video_seconds": settings.max_video_seconds,
        "max_upload_mb": settings.max_upload_mb,
        "capture_relay_configured": bool(settings.capture_relay_url),
        "telegram_configured": bool(settings.telegram_bot_token),
        "asset_storage_bytes": asset_bytes,
    }


app.include_router(items.router)
app.include_router(collections.router)
app.include_router(graph.router)
app.include_router(export.router)
app.include_router(jobs.router)


WEB_BUILD_DIR = (REPO_ROOT / "apps" / "web" / "build").resolve()


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa(full_path: str):
    """Serve the built SvelteKit PWA in single-process production mode."""
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="Not found")
    if not WEB_BUILD_DIR.exists():
        raise HTTPException(status_code=404, detail="Frontend build not found; run pnpm --dir apps/web build")

    candidate = (WEB_BUILD_DIR / full_path).resolve()
    if full_path and candidate.is_relative_to(WEB_BUILD_DIR) and candidate.is_file():
        return FileResponse(candidate)

    index_file = WEB_BUILD_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    raise HTTPException(status_code=404, detail="index.html not found")
