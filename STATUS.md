# Project Status (Kept)

**Current Phase:** Beta Release (MVP Complete; AI/STT model tuning and final verification before v1.0.0 tag)
**GitHub:** `dwskme/Kept` (private)

## Completed
- **Phase 0:** Git repo initialized (`main`), `PROJECT.md`, `DECISIONS.md` (ADRs 001–009), `.gitignore`, `.env.example`.
- **Phase 1–3 (Backend `services/api/`):** FastAPI + SQLAlchemy + Alembic (`0001_initial_schema`), SQLite WAL + FTS5 (`items_fts`), URL normalization + dedupe, dynamic categories/subcategories, visual-only mode (`visual_tag_only`), Knowledge Graph (`/api/graph`, `/api/links`), Obsidian Vault `.zip` export (`/api/export/obsidian`), durable SQLite job queue + restart-safe worker, best-effort media pipeline (`yt-dlp`, `youtube-transcript-api`, oEmbed, `trafilatura`, `ffmpeg`), and pluggable AI/STT providers (`mock` default; `ollama`, `openai_compatible`, `mlx_whisper`, `parakeet_mlx`, `groq` ready).
- **Phase 4 (Scripts):** Tolerant Instagram & TikTok official export importers (`scripts/import_instagram_export.py`, `scripts/import_tiktok_export.py`), safe SQLite + assets backup/restore (`scripts/backup_library.py`), and model benchmark harness (`scripts/benchmark_models.py`, verified on `gemma3:4b` and `qwen3.5:4b`).
- **Phase 5–6 (Frontend & Mobile):** SvelteKit SPA + Tailwind v4 + `@vite-pwa/sveltekit` (`apps/web/`) with Library, Item Detail (3-layer view + manual recovery), Inbox, interactive SVG Knowledge Graph (`/graph`), Collections, Settings, offline capture queue (`offlineQueue.ts`), Cloudflare Worker + KV capture relay (`services/relay/`), and mobile capture guide (`docs/MOBILE_CAPTURE.md`).

## Next Pass (When Ready for AI Tuning)
1. Collect 30–50 representative real saved clips (recipes, football drills, fitness, speaking, tech).
2. Benchmark `gemma4:e4b`, `qwen3.5:4b`, `qwen3-vl:8b`, `parakeet-mlx`, and `mlx-whisper` via `scripts/benchmark_models.py`.
3. Switch `AI_PROVIDER=ollama` / `STT_PROVIDER=mlx_whisper` (or `parakeet_mlx`) in `.env`.
