# Kept — Agent Instructions

Local-first Personal Knowledge Library turning saved social videos, links, screenshots, and notes into searchable knowledge capsules.

## Architecture & Key Paths
- `services/api/`: Python 3.12 (`uv`), FastAPI, SQLAlchemy, Alembic, SQLite + FTS5.
- `apps/web/`: SvelteKit (SPA mode), TypeScript, Tailwind CSS, `shadcn-svelte`, `@vite-pwa/sveltekit`.
- `data/`: Local runtime SQLite DB, assets, and temp files (gitignored).
- `PROJECT.md` / `DECISIONS.md` / `STATUS.md`: Canonical spec, ADRs, and current milestone.

## Core Commands
```bash
uv --directory services/api run pytest -v
uv --directory services/api run alembic upgrade head
uv --directory services/api run uvicorn app.main:app --reload
```

## Token-Efficiency & Code Discovery Rules
1. Read `STATUS.md` and `DECISIONS.md` before `PROJECT.md` to avoid loading full spec context unnecessarily.
2. Use `codebase-memory-mcp` (`search_graph`, `trace_path`, `get_code_snippet`) before falling back to full-directory grep/read.
3. Offload or search large command outputs with `context-mode` (`ctx_execute`, `ctx_search`); `rtk` already condenses CLI output.
4. Keep edits and reads targeted (`StartLine`/`EndLine`); never commit `data/` or `.env`.

## Project Skills
- `.agents/skills/last30days/`: Fresh model, benchmark, and ecosystem research across recent sources.
- `.agents/skills/hallmark/`: Anti-AI-slop UI design and auditing for `apps/web/`.
- `.agents/skills/human-git/`: Atomic feature-layer commits (1-5 files, <=300 LOC, Conventional Commits <=72 chars).

## Git Hygiene
Run `python3 scripts/check_commit_size.py` before committing; split DB, API, UI, and tests into separate human-sized commits.
