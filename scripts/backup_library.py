#!/usr/bin/env python3
"""
Safe SQLite + assets backup and restore utility for Kept.

Uses SQLite's online backup API (never blindly copies a live WAL database)
and bundles data/assets/ into a timestamped .tar.gz archive.

Usage:
  python3 scripts/backup_library.py backup
  python3 scripts/backup_library.py restore data/backups/kept-backup-YYYYMMDD-HHMMSS.tar.gz
"""
from __future__ import annotations

import argparse
import shutil
import sqlite3
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = REPO_ROOT / "data" / "library.sqlite3"
DEFAULT_ASSETS = REPO_ROOT / "data" / "assets"
DEFAULT_BACKUPS = REPO_ROOT / "data" / "backups"


def create_backup(db_path: Path, assets_dir: Path, backups_dir: Path) -> Path:
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    archive_path = backups_dir / f"kept-backup-{stamp}.tar.gz"

    with tempfile.TemporaryDirectory() as tmp:
        tmp_db = Path(tmp) / "library.sqlite3"
        if db_path.exists():
            src = sqlite3.connect(str(db_path))
            dst = sqlite3.connect(str(tmp_db))
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()

        with tarfile.open(archive_path, "w:gz") as tar:
            if tmp_db.exists():
                tar.add(tmp_db, arcname="library.sqlite3")
            if assets_dir.exists():
                tar.add(assets_dir, arcname="assets")

    return archive_path


def restore_backup(archive_path: Path, db_path: Path, assets_dir: Path) -> None:
    if not archive_path.exists():
        raise FileNotFoundError(f"Backup archive not found: {archive_path}")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        with tarfile.open(archive_path, "r:gz") as tar:
            tar.extractall(path=tmp_dir, filter="data")

        restored_db = tmp_dir / "library.sqlite3"
        if restored_db.exists():
            db_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(restored_db, db_path)

        restored_assets = tmp_dir / "assets"
        if restored_assets.exists():
            if assets_dir.exists():
                shutil.rmtree(assets_dir)
            shutil.copytree(restored_assets, assets_dir)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Safe backup & restore for Kept SQLite DB + assets")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("backup")
    p_res = sub.add_parser("restore")
    p_res.add_argument("archive", type=Path)

    args = parser.parse_args()
    if args.cmd == "backup":
        out = create_backup(DEFAULT_DB, DEFAULT_ASSETS, DEFAULT_BACKUPS)
        print(f"Backup created: {out}")
    elif args.cmd == "restore":
        restore_backup(args.archive, DEFAULT_DB, DEFAULT_ASSETS)
        print(f"Restored from: {args.archive}")
