# Architecture Decisions (Kept)

## ADR-001: Best-Effort Public Fetch + Clean Manual Fallback
- **Date:** 2026-12-20
- **Decision:** Use best-effort public fetch (`yt-dlp` for public video/audio, `youtube-transcript-api` for YouTube captions, platform oEmbed/OpenGraph for metadata, `trafilatura` for web articles) paired with an explicit availability state and seamless manual fallback (upload screenshot/video/audio or paste caption/transcript).
- **Why:** Instagram and TikTok frequently restrict or rate-limit unauthenticated video streams. Treating inaccessible sources as a first-class recoverable state avoids brittle scrapers and respects platform boundaries while still capturing most public content automatically.

## ADR-002: Pluggable AI/STT Providers (Defer Local Model Lock-In to Phase 3)
- **Date:** 2026-12-20
- **Decision:** Build a clean provider interface for both VLM/LLM (`AI_PROVIDER=mock | ollama | openai_compatible`) and STT (`STT_PROVIDER=mock | mlx_whisper | parakeet_mlx | groq`). Use `mock` or an optional free-tier API during Phases 1–2, and benchmark the latest laptop-class local models in Phase 3 before committing.
- **Why:** Lightweight local models improve rapidly. Decoupling the pipeline from any single runtime or checkpoint avoids premature gigabyte downloads and lets us benchmark the best models available when extraction is ready.

### Laptop-Class Local Model Shortlist (18 GB Apple M3 Pro — as of Dec 2026)
| Role | Top Candidates | Runtime | Notes |
|---|---|---|---|
| **General VLM (Vision + Text)** | `Gemma 4 e4b` (or 12B Q4) | Ollama / `mlx-vlm` | Strong visual perception & instruction following on 16–18 GB Macs |
| **OCR / Dense Text / Recipes / UI** | `Qwen3.5 4B` (~3.4 GB Q4) or `Qwen3-VL 8B` (Q4/Q8) | Ollama / `mlx-vlm` | Top-tier OCR & structured JSON; disable thinking mode for vision extraction |
| **Ultra-Fast Frame Triage** | `Moondream 2` / `SmolVLM` (<3B) | `mlx-vlm` / Ollama | Optional sub-3B filter if keyframe triage ever needs acceleration |
| **Fast English STT** | `parakeet-mlx` (`mlx-audio`) | MLX (Metal) | 5–6× faster than Whisper (RTF < 0.1×); best for English/European speech |
| **Multilingual / Noisy Audio STT** | `mlx-whisper` (`whisper-large-v3-turbo` 4-bit) | MLX (Metal) | Best accuracy across 99+ languages, accents, and background music |
| **Optional Free-Tier Cloud Fallback** | Gemini Flash (Google AI Studio), Groq (`whisper-large-v3-turbo`), OpenRouter (`:free`) | OpenAI-compatible / REST | Zero-cost optional speedup for bulk backlog; keep disabled by default for privacy |

## ADR-003: Single-Model Extraction + Universal Capsule Schema (v1)
- **Date:** 2026-12-20
- **Decision:** Start with one universal knowledge capsule schema (`title`, `summary`, `key_points`, `steps`, `caveats`, `missing_info`, `suggested_actions`, provenance tags) plus a flexible `category_fields` JSON object, extracted by a single multimodal model call. Defer dedicated decision models (`Laya`/`OpenJev`/`jevos`) and 7 bespoke category UIs until after evaluating 30–50 real items.
- **Why:** Cuts v1 complexity dramatically while preserving strict provenance and no-hallucination guarantees.

## ADR-004: Drop OpenCV + Tesseract OCR in Favor of FFmpeg + Native VLM Vision
- **Date:** 2026-12-20
- **Decision:** Use `ffmpeg` scene-change detection (`select='gt(scene,0.3)'`) + resizing for keyframe extraction, and rely on native VLM vision for reading on-screen text.
- **Why:** Eliminates heavy/brittle native dependencies (`opencv-python`, `tesseract`) while giving better OCR accuracy on stylized social-media captions.

## ADR-005: Always-On Phone Capture via Tailscale + Free Cloudflare Worker/KV Relay
- **Date:** 2026-12-20
- **Decision:** Use Tailscale for live private access to the MacBook web app, and pair it with a tiny free-tier Cloudflare Worker + KV endpoint as an always-on capture inbox when the MacBook is asleep or offline.
- **Why:** Works reliably from iOS Shortcuts, Android, or any browser regardless of whether the Mac is awake, at $0/month (100k req/day free tier).

## ADR-006: Frontend Stack — SvelteKit (SPA Mode) + Tailwind + `shadcn-svelte`
- **Date:** 2026-12-20
- **Decision:** Use SvelteKit configured in static/SPA mode (`@sveltejs/adapter-static`) with TypeScript, Tailwind CSS, `shadcn-svelte` UI components, and `@vite-pwa/sveltekit`.
- **Why:** Very lightweight bundle, clean reactivity, strong accessible UI primitives, and no redundant Node SSR server since FastAPI serves the API.

## ADR-007: Pin Python 3.12 via `uv`
- **Date:** 2026-12-20
- **Decision:** Use `uv` to pin Python 3.12 for `services/api` instead of the host's Homebrew Python 3.15.3.
- **Why:** Avoids missing prebuilt wheels for native dependencies (`pydantic-core`, `sqlalchemy`, `mlx`, etc.).

## ADR-008: English-Only Audio, Dynamic Categories & Visual-Only Mode
- **Date:** 2026-12-20
- **Decision:** Target English-only transcription (allowing background-music-only clips with no speech to gracefully resolve as visual-only items), make categories/subcategories dynamic and user-extensible (e.g., `football` → `shooting`, `passing_drills`), and support `visual_tag_only` extraction without forcing artificial summaries. No model fine-tuning — use structured JSON + few-shot prompting and `scripts/benchmark_models.py` to compare lightweight models.
- **Why:** Matches real saved content (sports drills, visual fashion/fitness clips with music) and avoids hallucinated filler descriptions.

## ADR-009: Interactive Knowledge Graph & Obsidian-Compatible Export
- **Date:** 2026-12-20
- **Decision:** Add an `item_links` table, a `/api/graph` endpoint, an interactive `/graph` mindmap view in SvelteKit, and an Obsidian-compatible Markdown vault export (`YAML frontmatter` + `[[wikilinks]]` + bundled keyframes).
- **Why:** Gives interconnected mindmap exploration inside Kept and zero lock-in portability to Obsidian/Notion with minimal schema complexity.
