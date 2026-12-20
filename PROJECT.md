# Kept — Personal Knowledge Library Specification

**Purpose:** Turn saved Instagram Reels, TikToks, YouTube videos, links, screenshots, and notes into a durable, searchable personal knowledge library. Preserve useful information even when the original social-media content becomes private, unavailable, or deleted. Access the same library from a phone and laptop, with local-first processing and zero paid AI API dependency.

**Status:** Active v1 specification (refined via design review). Update this document and [DECISIONS.md](DECISIONS.md) whenever architectural decisions change.

---

## 1. Product Vision & Principles

1. **Preserve knowledge, not just links.** The original URL is provenance, not the only copy.
2. **Preserve selectively.** Keep the smallest useful evidence set per content type (default: `knowledge_capsule`, not every full video).
3. **Local-first, zero recurring AI cost.** Run inference on the user's Apple Silicon Mac (M3 Pro, 18 GB RAM) via a pluggable provider interface. External free-tier APIs are strictly optional.
4. **Phone and laptop are first-class clients.** One responsive installable PWA with offline reading for cached items.
5. **Graceful failure.** Private, deleted, blocked, or login-gated links become explicit availability states with manual recovery — never silent data loss.
6. **AI is an assistant, not an authority.** Distinguish `source_claim`, `extracted_fact`, `model_interpretation`, `personal_note`, and `suggested_action`. Never invent missing quantities, reps, or citations.
7. **Simple, maintainable monolith.** SQLite + FTS5 + local filesystem + SQLite-backed job queue. No Postgres, Redis, Kafka, Docker, or vector DB in v1.
8. **User control.** User edits are preserved across reprocessing; the user controls preservation mode, retries, and deletion.

---

## 2. Core Data Model (Three Separate Layers)

Every saved item keeps three layers distinct in both SQLite and the UI:

### A. Source Record
- `platform` (`instagram`, `tiktok`, `youtube`, `web`, `manual`, `other`)
- `original_url` (stored verbatim) & `normalized_url` (tracking params stripped conservatively)
- `platform_item_id`, `creator_handle`, `original_title`, `original_caption`
- `source_availability` enum: `available`, `private_or_restricted`, `removed_or_deleted`, `login_required`, `blocked_or_rate_limited`, `invalid_url`, `network_error`, `unknown`, `not_checked`
- `import_method` (`manual`, `export`, `share_sheet`, `relay`, `upload`)

### B. Preserved Evidence
- Transcript text + timestamped segments (stored on disk/DB)
- Caption/description snapshot
- Cover/thumbnail + selected keyframes (sampled via `ffmpeg` scene detection, deduplicated, timestamped)
- User-provided uploads (screenshots, audio, video)
- Optional permitted original media copy (`offline_archive` mode)
- Asset metadata: relative path under `data/assets/`, SHA-256 hash, MIME type, byte size, `origin` (`platform`, `user_upload`, `generated`, `export`)

### C. Knowledge Record (Universal Capsule + Lightweight Visual Mode in v1)
- `category` (dynamic/user-extensible, seeded with `recipe`, `fashion`, `speaking`, `fitness`, `football`, `habit`, `learning`, `inspiration`, `misc`) & optional `subcategory` (e.g. `football` → `shooting`, `passing_drills`)
- `extraction_depth` (`full_capsule`, `visual_tag_only`, `link_only`) — visual-only or music-only clips (e.g. sports drills) do not force filler summaries; keyframes + category/subcategory + tags + optional short visual key points are first-class
- `title`, `summary` (optional for visual-only items)
- `key_points[]`, `steps[]`, `caveats[]`, `missing_info[]`, `suggested_actions[]` — each tagged with provenance type (`source_claim`, `extracted_fact`, `model_interpretation`, `personal_note`, `suggested_action`) and optional evidence reference (transcript segment or frame ID)
- `category_fields` (flexible JSON blob for category-specific details; dedicated rigid schemas deferred until after testing 30–50 real items)
- `preservation_mode` (`link_only`, `visual_snapshot`, `knowledge_capsule`, `offline_archive`)
- `review_status` (`unreviewed`, `needs_review`, `approved`) & `user_status` (`to_try`, `tried`, `reference`, `archived`)
- `personal_notes` (never overwritten by AI reprocessing)
- **Interconnected Knowledge Graph & Obsidian Export:** `item_links` table for explicit item-to-item relationships (`related`, `builds_on`, `variation_of`) plus automatic category/subcategory/tag edges, rendered in an interactive `/graph` mindmap view and exportable as an Obsidian-compatible Markdown vault (`YAML frontmatter` + `[[wikilinks]]` + bundled keyframes).

---

## 3. Technology Stack (v1)

| Layer | Choice | Notes |
|---|---|---|
| **Frontend** | SvelteKit (SPA mode) + TypeScript + Tailwind CSS + `shadcn-svelte` | Lightweight PWA (`@vite-pwa/sveltekit`), strong UI primitives |
| **Backend** | Python 3.12 (pinned via `uv`) + FastAPI + Pydantic v2 | Typed REST API, async-ready |
| **Database & Search** | SQLite + FTS5 + SQLAlchemy + Alembic | Single-user local DB; media bytes on filesystem under `data/assets/` |
| **Background Jobs** | SQLite-backed `processing_jobs` table + Python worker | Durable across restarts, bounded exponential retries |
| **Media Acquisition** | Best-effort public fetch (`yt-dlp`, `youtube-transcript-api`, oEmbed, `trafilatura`, `ffmpeg`) | Graceful fallback to manual screenshot/video upload or pasted caption |
| **AI & STT Layer** | Pluggable provider interface (`AI_PROVIDER`, `STT_PROVIDER`) | Use `mock` or free-tier API during Phases 1–2; benchmark latest laptop-class local models in Phase 3 |
| **Remote & Phone Capture** | Tailscale (private access to Mac) + free Cloudflare Worker/KV relay | Always-on capture from iOS/Android/browser even when MacBook is asleep |

---

## 4. Implementation Phases

- **Phase 0 — Project Setup & Baseline** *(current)*: Initialize Git, finalize architecture decisions, document laptop-class local model shortlist, configure `.gitignore` and `.env.example`.
- **Phase 1 — Core Library & Manual Capture**: Scaffold FastAPI + SQLite/FTS5 + Alembic and SvelteKit (`shadcn-svelte`) SPA. Implement manual URL/note capture, item detail, editing, tags, collections, local asset uploads, FTS5 search + filters, and source availability states.
- **Phase 2 — Durable Background Queue & Inbox**: Add SQLite-backed job queue, restart-safe worker lifecycle, retries, processing history, and Inbox UI.
- **Phase 3 — Media Evidence & Pluggable AI Extraction**: Wire `yt-dlp` / `youtube-transcript-api` / oEmbed / `trafilatura` / `ffmpeg` scene-based keyframe extraction, pluggable STT & VLM providers, universal knowledge capsule extraction with Pydantic validation, and review/edit workflow. Benchmark top laptop-class local models on 30–50 real saved items.
- **Phase 4 — Social Export Importers & Backlog Migration**: Tolerant Instagram & TikTok official export importers, deduplication, batch enrichment, and manual recovery flows.
- **Phase 5 — PWA, Phone Capture & Always-On Relay**: PWA manifest + service worker offline caching, Tailscale remote access setup, free Cloudflare Worker/KV capture relay, and iOS Shortcut.
- **Phase 6 — Backup, Export & Polish**: Safe SQLite + assets backup/restore, Markdown+assets export, Playwright E2E tests, and resilience testing.
- **Phase 7 — Optional Advanced Retrieval**: Local embeddings / hybrid search and cited local RAG only if FTS5 proves insufficient.

---

## 5. Security, Privacy & Data Integrity

- Never commit `data/`, `.env`, SQLite files, or personal media to Git.
- Never expose FastAPI to the public internet; use Tailscale + bearer token auth (`API_AUTH_TOKEN`).
- Never bypass platform logins, DRM, or anti-bot controls. Never auto-unsave or delete content on social platforms.
- Validate upload MIME types, file sizes, and storage paths (prevent path traversal).
- Keep all AI writes validated by Pydantic and executed by deterministic Python code.
