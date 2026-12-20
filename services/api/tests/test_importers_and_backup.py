from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from backup_library import create_backup, restore_backup  # noqa: E402
from import_instagram_export import import_instagram_payloads  # noqa: E402
from import_tiktok_export import import_tiktok_payloads  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.fts import ensure_fts_table  # noqa: E402
from app.db.session import create_sqlite_engine  # noqa: E402
from app.models.entities import Item  # noqa: E402


def _make_session(tmp_path: Path):
    db_file = tmp_path / "test_import.sqlite3"
    engine = create_sqlite_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    ensure_fts_table(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    return db_file, engine, Session


def test_instagram_importer_tolerant_and_dedupe(tmp_path: Path):
    _db_file, engine, Session = _make_session(tmp_path)
    payload = {
        "saved_saved_media": [
            {
                "title": "chef_pasta",
                "string_map_data": {
                    "Saved on": {"href": "https://www.instagram.com/reel/IG001/?igsh=abc"}
                },
            },
            {
                "title": "chef_pasta_dup",
                "string_map_data": {
                    "Saved on": {"href": "https://instagram.com/reels/IG001/?utm_source=ig"}
                },
            },
            {
                "title": "missing_link_entry",
                "string_map_data": {"Saved on": {"timestamp": 1700000000}},
            },
        ]
    }
    with Session() as db:
        rep = import_instagram_payloads([payload], db=db)
        assert rep.imported == 1
        assert rep.duplicates == 1
        assert rep.missing_url == 1
        assert rep.parse_errors == 0
        assert db.query(Item).count() == 1
    engine.dispose()


def test_tiktok_importer_json_and_txt(tmp_path: Path):
    _db_file, engine, Session = _make_session(tmp_path)
    json_payload = {
        "Activity": {
            "Favorite Videos": {
                "FavoriteVideoList": [
                    {"Date": "2026-01-01", "Link": "https://www.tiktok.com/@coach/video/111222333?is_from_webapp=1"},
                    {"Date": "2026-01-02", "Link": "https://www.tiktok.com/@coach/video/444555666"},
                ]
            }
        }
    }
    txt_payload = "Link: https://www.tiktok.com/@coach/video/111222333\nLink: https://www.tiktok.com/@chef/video/777888999\n"
    with Session() as db:
        rep = import_tiktok_payloads([json_payload, txt_payload], db=db)
        assert rep.imported == 3
        assert rep.duplicates == 1
        assert db.query(Item).count() == 3
    engine.dispose()


def test_backup_and_restore_roundtrip(tmp_path: Path):
    db_file = tmp_path / "library.sqlite3"
    assets_dir = tmp_path / "assets"
    backups_dir = tmp_path / "backups"
    assets_dir.mkdir()
    (assets_dir / "keyframes").mkdir()
    sample_img = assets_dir / "keyframes" / "frame1.jpg"
    sample_img.write_bytes(b"fake-jpeg-bytes")

    conn = sqlite3.connect(str(db_file))
    conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)")
    conn.execute("INSERT INTO notes (body) VALUES ('preserved knowledge')")
    conn.commit()
    conn.close()

    archive = create_backup(db_file, assets_dir, backups_dir)
    assert archive.exists()

    # Wipe originals and restore
    db_file.unlink()
    sample_img.unlink()
    restore_backup(archive, db_file, assets_dir)

    assert sample_img.read_bytes() == b"fake-jpeg-bytes"
    conn2 = sqlite3.connect(str(db_file))
    rows = conn2.execute("SELECT body FROM notes").fetchall()
    conn2.close()
    assert rows == [("preserved knowledge",)]
