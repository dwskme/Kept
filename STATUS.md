# Project Status (Kept)

**Current Phase:** Phase 0 — Project Setup & Baseline (Complete)
**Next Phase:** Phase 1 — Core Library & Manual Capture

## Completed
- Audited local MacBook specs (Apple M3 Pro, 18 GB RAM, 227 GB free SSD, macOS 26.4.1; `uv`, `node` v24, `pnpm`, `ollama`, `ffmpeg`, `git` available).
- Completed architectural design review (`/grill-me`) and locked in v1 decisions in [DECISIONS.md](DECISIONS.md).
- Researched laptop-class local VLM & STT candidates (`Gemma 4 e4b`, `Qwen3.5 4B` / `Qwen3-VL 8B`, `parakeet-mlx`, `mlx-whisper`) and free-tier APIs.
- Initialized Git repository (`main`) with `.gitignore`, `.env.example`, `README.md`, `PROJECT.md`, `DECISIONS.md`, and `STATUS.md`.

## Next Concrete Tasks (Phase 1)
1. Scaffold `services/api` with `uv` (Python 3.12), FastAPI, SQLAlchemy, Alembic, SQLite + FTS5, and initial migrations.
2. Implement core REST API: items CRUD, manual URL/note capture, URL normalization + duplicate detection, local asset upload/serving, tags, collections, and FTS5 search + filters.
3. Scaffold `apps/web` with SvelteKit (SPA mode), Tailwind CSS, and `shadcn-svelte`.
4. Build core UI: Library (search + filters), Capture/Add modal, Item Detail (3-layer view + inline edit), and Collections.
5. Write backend `pytest` tests for capture, deduplication, FTS5 search, and availability states.
