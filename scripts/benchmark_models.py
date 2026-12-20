#!/usr/bin/env python3
"""
Kept — Lightweight Local Model Benchmark Harness.

Compare 2-3 laptop-class models (e.g. qwen3.5:4b, gemma4:e4b, or mock) side-by-side
on representative personal-library samples:
  - Latency (seconds)
  - Strict Pydantic JSON schema validity
  - Category / subcategory accuracy
  - Extraction depth (full_capsule vs visual_tag_only)
  - Non-hallucination (missing quantities stay in missing_info)

Usage:
  uv --directory services/api run python ../../scripts/benchmark_models.py --models mock qwen3.5:4b
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1] / "services" / "api"
sys.path.insert(0, str(API_DIR))

from app.services.ai_provider import MockAIProvider, OllamaAIProvider  # noqa: E402

SAMPLES = [
    {
        "name": "football_visual_passing_drill",
        "platform": "instagram",
        "title": "One-touch triangle passing drill",
        "caption": "Quick 3-cone triangle passing drill to sharpen first touch and body shape #football #soccer",
        "transcript": None,
        "expected_category": "football",
        "expected_depth": "visual_tag_only",
    },
    {
        "name": "recipe_spoken_missing_qty",
        "platform": "tiktok",
        "title": "10-minute garlic butter pasta",
        "caption": "Best quick weeknight pasta!",
        "transcript": (
            "Boil your pasta in salted water. In a pan melt some butter with sliced garlic "
            "until fragrant, add a ladle of pasta water, toss the pasta in with parmesan and black pepper."
        ),
        "expected_category": "recipe",
        "expected_depth": "full_capsule",
    },
    {
        "name": "speaking_technique",
        "platform": "youtube",
        "title": "Stop saying um in presentations",
        "caption": "Replace filler words with a deliberate 1-second pause.",
        "transcript": (
            "When you feel an 'um' or 'uh' coming, close your mouth and pause for one full second. "
            "Silence feels long to you, but to the audience it sounds confident and deliberate. "
            "Practice by recording a 60-second summary of your day without filler words."
        ),
        "expected_category": "speaking",
        "expected_depth": "full_capsule",
    },
]


def run_benchmark(models: list[str], ollama_url: str) -> int:
    results = []
    for model_spec in models:
        provider = MockAIProvider() if model_spec == "mock" else OllamaAIProvider(base_url=ollama_url, model=model_spec)
        print(f"\n=== Model: {model_spec} ===")
        for sample in SAMPLES:
            t0 = time.perf_counter()
            try:
                out = provider.extract(
                    title=sample["title"],
                    caption=sample["caption"],
                    transcript=sample["transcript"],
                    article_text=None,
                    personal_notes=None,
                    platform=sample["platform"],
                    image_paths=[],
                )
                elapsed = round(time.perf_counter() - t0, 2)
                cat_ok = out.category == sample["expected_category"]
                depth_ok = out.extraction_depth == sample["expected_depth"]
                row = {
                    "model": model_spec,
                    "sample": sample["name"],
                    "ok": True,
                    "latency_s": elapsed,
                    "category": out.category,
                    "subcategory": out.subcategory,
                    "depth": out.extraction_depth,
                    "cat_ok": cat_ok,
                    "depth_ok": depth_ok,
                    "missing_info_count": len(out.missing_info),
                    "key_points_count": len(out.key_points),
                }
                print(
                    f"  [PASS] {sample['name']:32s} | {elapsed:5.2f}s | "
                    f"cat={out.category}/{out.subcategory or '-'} | depth={out.extraction_depth} | "
                    f"pts={len(out.key_points)} missing={len(out.missing_info)}"
                )
            except Exception as exc:
                elapsed = round(time.perf_counter() - t0, 2)
                row = {"model": model_spec, "sample": sample["name"], "ok": False, "latency_s": elapsed, "error": str(exc)}
                print(f"  [FAIL] {sample['name']:32s} | {elapsed:5.2f}s | {exc}")
            results.append(row)

    out_path = Path(__file__).resolve().parents[1] / "data" / "temp" / "benchmark_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2))
    print(f"\nSaved benchmark report to {out_path}")
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", default=["mock"])
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    args = parser.parse_args()
    raise SystemExit(run_benchmark(args.models, args.ollama_url))
