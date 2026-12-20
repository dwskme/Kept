# Kept

> A local-first, multi-user **Personal Knowledge Library** that turns saved Instagram Reels, TikToks, YouTube videos, web links, and notes into a visual, searchable knowledge archive — running on your own Apple Silicon Mac with zero paid AI API dependencies.

## Highlights

- **Visual-First, Mobile-First UI:** Sidebar-free floating glass navigation, Pinterest/Cosmos-style masonry feed, 2×2 mosaic Boards with drag-and-drop & auto-organization, YouTube-style Watch/Detail view with a collapsible Related sidebar, and an interactive Knowledge Graph (`/graph`).
- **4 Switchable Themes:** `Atelier` (Warm Gallery), `Midnight` (Cinema Dark), `Matcha` (Botanical), and `Sunset` (Warm Dusk).
- **100% Local AI & Speech-to-Text:** Powered by **Ollama** (`gemma3:4b`, `qwen3.5:4b`, etc.) + **MLX Whisper** (`mlx-whisper` on Apple Silicon Metal), with a hardened Master Prompt (anti-hook & prompt-injection guardrails) and an in-app model switcher.
- **Multi-Account Hosting with Zero-Content Privacy:** Share your Mac-hosted instance with friends or family via Tailscale. Every account has strict per-user data isolation; the instance owner's Admin dashboard shows **only** aggregate item counts, queue status, and storage bytes — never anyone's saved links or notes.
- **Portable & Durable:** SQLite (WAL + FTS5) + local filesystem assets, tolerant Instagram/TikTok export importers, safe online SQLite+assets backup/restore, and 1-click **Obsidian Vault (`.zip`)** export.

## Quick Start

```bash
cp .env.example .env
./scripts/start_kept.sh              # Local Mac: http://127.0.0.1:8000
./scripts/start_kept.sh --tailscale  # Share privately on Tailscale: http://<mac-ip>:8000
```

On first visit, Kept guides you through creating the **Owner (Admin)** account. From **Settings**, you can create accounts for friends/family, toggle self-signup, switch local Ollama models, or export your Obsidian vault.

## Architecture

- **`apps/web/`**: SvelteKit (SPA mode) + TypeScript + Tailwind CSS v4 + `@vite-pwa/sveltekit` (installable PWA + Android Web Share Target)
- **`services/api/`**: Python 3.12 (`uv`) + FastAPI + SQLAlchemy + Alembic + SQLite FTS5 + durable background job worker
- **`services/relay/`**: Optional free Cloudflare Worker + KV capture relay
- **`scripts/`**: `start_kept.sh`, `import_instagram_export.py`, `import_tiktok_export.py`, `backup_library.py`, `benchmark_models.py`

## Development & Verification

```bash
# Backend tests & lint
uv --directory services/api run pytest -v
uv --directory services/api run ruff check app tests

# Frontend typecheck & production PWA build
pnpm --dir apps/web check && pnpm --dir apps/web build
```

## Documentation

- [PROJECT.md](PROJECT.md) — Canonical product & engineering specification
- [DECISIONS.md](DECISIONS.md) — Architecture Decision Records (ADRs)
- [STATUS.md](STATUS.md) — Current milestone status
- [docs/MOBILE_CAPTURE.md](docs/MOBILE_CAPTURE.md) — Private Telegram Bot, Android PWA Share Target, and Tailscale guide
