# Kept — Project Memory Log

## 2026-12-20 — MVP Implemented (Phases 0–6)
- **Backend (`services/api/`):** FastAPI + SQLAlchemy + Alembic (`0001_initial_schema`) + SQLite WAL + FTS5 (`items_fts`), durable job worker (`app/workers/job_worker.py`), best-effort media pipeline (`yt-dlp`, `youtube-transcript-api`, oEmbed, `trafilatura`, `ffmpeg`), pluggable AI/STT providers (`mock` default; `ollama`, `openai_compatible`, `mlx_whisper`, `parakeet_mlx`, `groq` ready), Knowledge Graph (`/api/graph`, `/api/links`), and Obsidian Vault `.zip` export (`/api/export/obsidian`).
- **Frontend (`apps/web/`):** SvelteKit SPA + Tailwind v4 + `@vite-pwa/sveltekit` with Hallmark design tokens (`app.css`), offline capture queue (`offlineQueue.ts`), Library, Item Detail (3-layer view + manual recovery), Inbox, interactive SVG Knowledge Graph (`/graph`), Collections, and Settings.
- **Scripts & Relay:** `import_instagram_export.py`, `import_tiktok_export.py`, `backup_library.py`, `benchmark_models.py`, and `services/relay/` (Cloudflare Worker + KV).
- **Deferred intentionally:** Final local AI/STT model selection & live benchmarking on the user's real 30–50 saved clips (user requested doing AI model tuning last).
