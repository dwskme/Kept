from __future__ import annotations

import asyncio
import shutil
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

import app.models
from app.api.routes import auth, collections, export, graph, items, jobs
from app.core.auth import get_current_user, require_admin
from app.core.config import REPO_ROOT, settings
from app.db.base import Base
from app.db.fts import ensure_fts_table
from app.db.session import engine, get_db
from app.models.entities import User
from app.services.prompts import DEFAULT_MASTER_PROMPT
from app.services.runtime_config import (
    get_effective_ai_config,
    get_effective_max_video_seconds,
    get_effective_stt_config,
    get_runtime_overrides,
    list_available_ollama_models,
    update_runtime_overrides,
)
from app.workers.job_worker import worker_loop


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    for leftover in settings.temp_root.glob("job_*"):
        if leftover.is_dir():
            shutil.rmtree(leftover, ignore_errors=True)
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


class RuntimeSettingsPatch(BaseModel):
    ai_provider: str | None = None
    ai_model: str | None = None
    stt_provider: str | None = None
    stt_model: str | None = None
    master_prompt_notes: str | None = None
    allow_signup: str | None = None
    max_video_seconds: str | None = None


@app.get("/api/settings")
def get_runtime_settings(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    asset_bytes = 0
    if settings.asset_root.exists():
        for p in settings.asset_root.rglob("*"):
            if p.is_file():
                asset_bytes += p.stat().st_size
    ai_cfg = get_effective_ai_config(db)
    stt_cfg = get_effective_stt_config(db)
    overrides = get_runtime_overrides(db)
    return {
        "app_env": settings.app_env,
        "ai_provider": ai_cfg["ai_provider"],
        "ai_model": ai_cfg["ai_model"],
        "master_prompt_notes": ai_cfg["master_prompt_notes"],
        "default_master_prompt": DEFAULT_MASTER_PROMPT,
        "stt_provider": stt_cfg["stt_provider"],
        "stt_model": stt_cfg["stt_model"],
        "allow_signup": overrides.get("allow_signup", "false").lower() == "true",
        "max_frames_per_item": settings.max_frames_per_item,
        "max_video_seconds": get_effective_max_video_seconds(db),
        "max_upload_mb": settings.max_upload_mb,
        "capture_relay_configured": bool(settings.capture_relay_url),
        "telegram_configured": bool(settings.telegram_bot_token),
        "asset_storage_bytes": asset_bytes,
    }


@app.patch("/api/settings")
def patch_runtime_settings(
    payload: RuntimeSettingsPatch,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    update_runtime_overrides(db, payload.model_dump(exclude_none=False))
    return get_runtime_settings(_admin, db)


@app.get("/api/models")
def list_models(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    ai_cfg = get_effective_ai_config(db)
    stt_cfg = get_effective_stt_config(db)
    return {
        "active_ai_provider": ai_cfg["ai_provider"],
        "active_ai_model": ai_cfg["ai_model"],
        "active_stt_provider": stt_cfg["stt_provider"],
        "active_stt_model": stt_cfg["stt_model"],
        "ollama_models": list_available_ollama_models(),
        "ai_providers": ["ollama", "mock", "openai_compatible"],
        "stt_providers": ["mlx_whisper", "parakeet_mlx", "mock", "groq"],
    }


app.include_router(auth.router)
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
