#!/usr/bin/env python3
"""Check staged git changes for human-sized, atomic commit hygiene.

Usage:
  python3 scripts/check_commit_size.py           # Warn if oversized or mixed layers
  python3 scripts/check_commit_size.py --strict  # Exit 1 on violations
"""
from __future__ import annotations

import argparse
import subprocess
import sys

IGNORED_LOCKFILES = {
    "pnpm-lock.yaml",
    "package-lock.json",
    "yarn.lock",
    "uv.lock",
    "Cargo.lock",
    "poetry.lock",
}

MAX_FILES = 5
MAX_NET_LINES = 300


def get_staged_numstat() -> list[tuple[int, int, str]]:
    res = subprocess.run(
        ["git", "diff", "--cached", "--numstat"],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        print("Error: unable to inspect staged diff (not a git repo?).", file=sys.stderr)
        sys.exit(2)

    rows: list[tuple[int, int, str]] = []
    for line in res.stdout.splitlines():
        parts = line.split("\t", 2)
        if len(parts) != 3:
            continue
        added_s, deleted_s, path = parts
        added = int(added_s) if added_s.isdigit() else 0
        deleted = int(deleted_s) if deleted_s.isdigit() else 0
        rows.append((added, deleted, path))
    return rows


def detect_layers(paths: list[str]) -> set[str]:
    layers: set[str] = set()
    for p in paths:
        if any(p.endswith(lock) for lock in IGNORED_LOCKFILES):
            continue
        if p.startswith("apps/web/") or p.endswith((".svelte", ".tsx", ".jsx", ".css")):
            layers.add("frontend")
        elif "/tests/" in p or p.startswith("tests/") or "test_" in p or p.endswith(".test.ts"):
            layers.add("tests")
        elif "alembic/" in p or "/migrations/" in p or p.endswith("entities.py"):
            layers.add("db")
        elif p.startswith("services/") or p.endswith(".py"):
            layers.add("backend")
        elif p.endswith(".md") or p.startswith("docs/"):
            layers.add("docs")
        else:
            layers.add("config")
    return layers


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate staged git commit size and focus.")
    parser.add_argument("--strict", action="store_true", help="Exit 1 when warnings trigger.")
    args = parser.parse_args()

    rows = get_staged_numstat()
    if not rows:
        print("No staged changes found.")
        return 0

    counted = [r for r in rows if not any(r[2].endswith(lock) for lock in IGNORED_LOCKFILES)]
    file_count = len(counted)
    net_lines = sum(a + d for a, d, _ in counted)
    layers = detect_layers([r[2] for r in counted])

    warnings: list[str] = []
    if file_count > MAX_FILES:
        warnings.append(f"Too many staged files ({file_count} > {MAX_FILES}). Split into smaller layer commits.")
    if net_lines > MAX_NET_LINES:
        warnings.append(f"Diff is large ({net_lines} changed lines > {MAX_NET_LINES}). Split by feature step.")
    if "frontend" in layers and ("backend" in layers or "db" in layers):
        warnings.append(f"Mixed layers staged together ({', '.join(sorted(layers))}). Commit backend/db separately from frontend.")

    print(f"Staged: {file_count} file(s), {net_lines} changed line(s), layers={sorted(layers)}")
    for w in warnings:
        print(f"  WARN: {w}")

    if warnings and args.strict:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
