# Kept

A local-first, cross-device **Personal Knowledge Library** that turns saved Instagram Reels, TikToks, YouTube videos, web links, screenshots, and notes into durable, searchable knowledge capsules — preserved even if the original social-media post is deleted or goes private.

## Architecture (v1)

- **Frontend:** SvelteKit (SPA mode) + TypeScript + Tailwind CSS + `shadcn-svelte` (installable PWA)
- **Backend:** Python (3.12 via `uv`) + FastAPI + SQLAlchemy + Alembic
- **Database & Search:** SQLite + FTS5 + local filesystem asset storage
- **Background Jobs:** SQLite-backed durable job queue + Python worker
- **Media Acquisition:** Best-effort public fetch (`yt-dlp`, `youtube-transcript-api`, oEmbed, `trafilatura`, `ffmpeg`) with clean fallback to manual upload/paste
- **AI / STT Layer:** Pluggable provider interface (`mock` / free-tier API during early phases; local Apple Silicon models like `Gemma 4 e4b` / `Qwen3.5 4B` + `mlx-whisper` / `parakeet-mlx` benchmarked in Phase 3)
- **Remote & Mobile Capture:** Tailscale for private access to the Mac + lightweight free Cloudflare Worker/KV relay for always-on capture when the Mac is asleep

## Project Docs

- [PROJECT.md](PROJECT.md) — Canonical product & engineering specification
- [DECISIONS.md](DECISIONS.md) — Architecture Decision Records (ADRs) & local model shortlist
- [STATUS.md](STATUS.md) — Current phase, completed milestones, and next concrete task

## Quick Start (coming in Phase 1)

```bash
cp .env.example .env
# Phase 1 will scaffold services/api (uv + FastAPI) and apps/web (pnpm + SvelteKit)
```
