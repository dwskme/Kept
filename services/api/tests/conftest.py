from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.fts import ensure_fts_table
from app.db.session import create_sqlite_engine, get_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_library.sqlite3"
    engine = create_sqlite_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    ensure_fts_table(engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

    old_asset_root = settings.asset_root
    old_temp_root = settings.temp_root
    old_env = settings.app_env
    old_auth = settings.api_auth_token
    old_ai = settings.ai_provider
    old_stt = settings.stt_provider
    settings.app_env = "test"
    settings.api_auth_token = ""
    settings.ai_provider = "mock"
    settings.stt_provider = "mock"
    settings.asset_root = tmp_path / "assets"
    settings.temp_root = tmp_path / "temp"
    settings.ensure_dirs()

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    settings.app_env = old_env
    settings.api_auth_token = old_auth
    settings.ai_provider = old_ai
    settings.stt_provider = old_stt
    settings.asset_root = old_asset_root
    settings.temp_root = old_temp_root
    engine.dispose()
