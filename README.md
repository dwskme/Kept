# Kept

A local-first, cross-device **Personal Knowledge Library** that turns saved Instagram Reels, TikToks, YouTube videos, web links, screenshots, and notes into durable, searchable knowledge capsules — preserved even if the original social-media post is deleted or goes private.

## Architecture (v1)

- **Frontend (`apps/web/`):** SvelteKit (SPA mode) + TypeScript + Tailwind CSS v4 + `@vite-pwa/sveltekit`
- **Backend (`services/api/`):** Python 3.12 (`uv`) + FastAPI + SQLAlchemy + Alembic
- **Database & Search:** SQLite (WAL) + FTS5 + local filesystem asset storage (`data/assets/`)
- **Background Jobs:** SQLite-backed durable job queue + Python worker
- **Media Acquisition:** Best-effort public fetch (`yt-dlp`, `youtube-transcript-api`, oEmbed, `trafilatura`, `ffmpeg`) with manual screenshot/video/transcript recovery
- **Knowledge Graph & Portability:** Interactive `/graph` mindmap + Obsidian-compatible Vault `.zip` export (`YAML frontmatter` + `[[wikilinks]]` + keyframes)
- **Remote & Mobile Capture (`services/relay/`):** Tailscale private access + free Cloudflare Worker/KV relay + iOS Shortcut ([docs/MOBILE_CAPTURE.md](docs/MOBILE_CAPTURE.md))

## Quick Start (v1.0.0)

### Single-process production mode (recommended for daily & Tailscale use)
```bash
cp .env.example .env
./scripts/start_kept.sh              # Localhost: http://127.0.0.1:8000
./scripts/start_kept.sh --tailscale  # Private tailnet: http://<mac-tailscale-ip>:8000
```

### Two-process dev mode
```bash
uv --directory services/api run alembic upgrade head
uv --directory services/api run uvicorn app.main:app --reload
pnpm --dir apps/web dev
```

## Tests, Build & Utilities

```bash
# Backend tests (10/10)
uv --directory services/api run pytest -v

# Frontend typecheck & production PWA build
pnpm --dir apps/web check && pnpm --dir apps/web build

# Import official Instagram or TikTok data exports
uv --directory services/api run python ../../scripts/import_instagram_export.py /path/to/export.zip
uv --directory services/api run python ../../scripts/import_tiktok_export.py /path/to/tiktok_export.zip

# Safe SQLite + assets backup & restore
python3 scripts/backup_library.py backup
python3 scripts/backup_library.py restore data/backups/kept-backup-YYYYMMDD-HHMMSS.tar.gz

# Benchmark local Ollama models (when ready for AI tuning)
uv --directory services/api run python ../../scripts/benchmark_models.py --models mock qwen3.5:4b gemma3:4b
```

## Project Docs

- [PROJECT.md](PROJECT.md) — Canonical product & engineering specification
- [DECISIONS.md](DECISIONS.md) — Architecture Decision Records (ADRs) & local model shortlist
- [STATUS.md](STATUS.md) — Current milestone status and next steps
- [docs/MOBILE_CAPTURE.md](docs/MOBILE_CAPTURE.md) — Tailscale + iOS Shortcut + Cloudflare Relay guide
