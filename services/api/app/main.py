from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import collections, export, graph, items
from app.core.config import settings
from app.db.base import Base
from app.db.fts import ensure_fts_table
from app.db.session import engine
import app.models  # noqa: F401


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    Base.metadata.create_all(bind=engine)
    ensure_fts_table(engine)
    yield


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
        "stt_provider": settings.stt_provider,
    }


app.include_router(items.router)
app.include_router(collections.router)
app.include_router(graph.router)
app.include_router(export.router)
