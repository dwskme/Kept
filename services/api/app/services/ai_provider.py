from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any, Protocol

import httpx
from pydantic import BaseModel, Field

from app.core.config import settings
from app.schemas.api import ExtractionDepth, ProvenanceEntry


class ExtractedCapsule(BaseModel):
    category: str = "misc"
    subcategory: str | None = None
    extraction_depth: ExtractionDepth = "full_capsule"
    title: str
    summary: str = ""
    key_points: list[ProvenanceEntry] = Field(default_factory=list)
    steps: list[ProvenanceEntry] = Field(default_factory=list)
    caveats: list[ProvenanceEntry] = Field(default_factory=list)
    missing_info: list[ProvenanceEntry] = Field(default_factory=list)
    suggested_actions: list[ProvenanceEntry] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    category_fields: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=0.75, ge=0.0, le=1.0)
    needs_review: bool = False


SYSTEM_PROMPT = """You are a precise personal knowledge archivist for an English-only knowledge library called Kept.
Given source metadata, optional transcript, optional caption/notes, and optional video keyframes, return ONLY valid JSON matching this schema:
{
  "category": "short_lowercase_slug (e.g. recipe, football, fitness, fashion, speaking, habit, learning, inspiration, misc — or create a clean fitting category)",
  "subcategory": "optional_lowercase_slug (e.g. passing_drills, shooting, pasta, shoulder_mobility, outfits) or null",
  "extraction_depth": "full_capsule | visual_tag_only | link_only",
  "title": "concise descriptive title",
  "summary": "concise summary, or empty string if visual_tag_only",
  "key_points": [{"text": "...", "provenance": "source_claim|extracted_fact|model_interpretation", "evidence_ref": "transcript|caption|frame_1|null"}],
  "steps": [{"text": "...", "provenance": "extracted_fact", "evidence_ref": "transcript|frame_1|null"}],
  "caveats": [{"text": "...", "provenance": "extracted_fact|model_interpretation", "evidence_ref": null}],
  "missing_info": [{"text": "...", "provenance": "extracted_fact", "evidence_ref": null}],
  "suggested_actions": [{"text": "...", "provenance": "suggested_action", "evidence_ref": null}],
  "tags": ["lowercase_tag_1", "lowercase_tag_2"],
  "category_fields": {},
  "confidence": 0.0_to_1.0,
  "needs_review": false
}

STRICT RULES:
1. NEVER invent missing recipe quantities, cooking times, exercise sets/reps, or claims not supported by the provided evidence. Put unstated details in missing_info.
2. If the clip is visual-only or background-music-only (e.g. a football/soccer shooting or passing drill, outfit showcase) with little or no speech, set extraction_depth="visual_tag_only". Do NOT pad a forced description — categorize it cleanly (e.g. category="football", subcategory="passing_drills"), add useful tags, and include only brief factual visual key_points if clearly visible.
3. Distinguish provenance honestly: use "source_claim" for direct statements, "extracted_fact" for structured facts, "model_interpretation" for inference, and "suggested_action" for next steps.
4. Output ONLY raw JSON with no markdown fences."""


def _build_user_prompt(
    title: str | None,
    caption: str | None,
    transcript: str | None,
    article_text: str | None,
    personal_notes: str | None,
    platform: str,
    frame_count: int,
) -> str:
    parts = [f"Platform: {platform}", f"Attached keyframes: {frame_count}"]
    if title:
        parts.append(f"Original Title: {title}")
    if caption:
        parts.append(f"Caption/Description:\n{caption[:2000]}")
    if transcript:
        parts.append(f"Transcript (English):\n{transcript[:6000]}")
    if article_text:
        parts.append(f"Article Text:\n{article_text[:6000]}")
    if personal_notes:
        parts.append(f"User Notes:\n{personal_notes[:1500]}")
    return "\n\n".join(parts)


def _parse_json_response(raw_text: str) -> ExtractedCapsule:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    # Extract first JSON object if surrounded by extra prose
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start : end + 1]
    data = json.loads(text)
    return ExtractedCapsule.model_validate(data)


class AIProvider(Protocol):
    model_name: str

    def extract(
        self,
        *,
        title: str | None,
        caption: str | None,
        transcript: str | None,
        article_text: str | None,
        personal_notes: str | None,
        platform: str,
        image_paths: list[Path],
    ) -> ExtractedCapsule: ...


class MockAIProvider:
    """Fast, deterministic placeholder provider for development and automated tests."""

    model_name = "mock-heuristic-v1"

    def extract(
        self,
        *,
        title: str | None,
        caption: str | None,
        transcript: str | None,
        article_text: str | None,
        personal_notes: str | None,
        platform: str,
        image_paths: list[Path],
    ) -> ExtractedCapsule:
        blob = " ".join(x for x in (title, caption, transcript, article_text, personal_notes) if x).lower()

        category = "misc"
        subcategory = None
        tags: list[str] = []

        if any(k in blob for k in ("soccer", "football", "passing", "shooting", "dribbling", "first touch")):
            category = "football"
            if any(k in blob for k in ("shoot", "finishing", "strike", "volley")):
                subcategory = "shooting"
                tags.extend(["football", "shooting", "drills"])
            elif any(k in blob for k in ("pass", "triangle", "rondo", "first touch")):
                subcategory = "passing_drills"
                tags.extend(["football", "passing", "drills"])
            else:
                subcategory = "training"
                tags.extend(["football", "training"])
        elif any(k in blob for k in ("recipe", "pasta", "cook", "bake", "ingredients", "tbsp", "garlic")):
            category = "recipe"
            subcategory = "quick_meal"
            tags.extend(["recipe", "cooking"])
        elif any(k in blob for k in ("outfit", "fashion", "styling", "jacket", "trousers", "colour", "color")):
            category = "fashion"
            subcategory = "outfits"
            tags.extend(["fashion", "style"])
        elif any(k in blob for k in ("gym", "shoulder", "mobility", "workout", "squat", "exercise", "form")):
            category = "fitness"
            subcategory = "training"
            tags.extend(["fitness", "form"])
        elif any(k in blob for k in ("speaking", "presentation", "voice", "communication", "storytelling")):
            category = "speaking"
            subcategory = "delivery"
            tags.extend(["speaking", "communication"])
        elif any(k in blob for k in ("habit", "routine", "productivity", "focus", "morning")):
            category = "habit"
            subcategory = "routine"
            tags.extend(["habits", "productivity"])
        elif any(k in blob for k in ("python", "sql", "architecture", "algorithm", "code", "system", "api")):
            category = "learning"
            subcategory = "engineering"
            tags.extend(["learning", "tech"])

        has_text = bool((transcript and len(transcript.split()) > 8) or (article_text and len(article_text.split()) > 15))
        extraction_depth: ExtractionDepth = "full_capsule" if has_text else ("visual_tag_only" if image_paths or category in {"football", "fashion"} else "full_capsule")

        resolved_title = (title or "").strip() or f"{category.title()} {subcategory or 'Note'}".strip()
        summary = ""
        key_points: list[ProvenanceEntry] = []

        if extraction_depth == "visual_tag_only":
            if caption:
                key_points.append(ProvenanceEntry(text=caption[:180], provenance="source_claim", evidence_ref="caption"))
            if image_paths:
                key_points.append(
                    ProvenanceEntry(
                        text=f"Preserved {len(image_paths)} visual keyframe(s) for reference.",
                        provenance="extracted_fact",
                        evidence_ref="frame_1",
                    )
                )
        else:
            source_text = (transcript or article_text or caption or personal_notes or "").strip()
            summary = source_text[:240] + ("..." if len(source_text) > 240 else "")
            if source_text:
                key_points.append(
                    ProvenanceEntry(
                        text=source_text[:160],
                        provenance="source_claim",
                        evidence_ref="transcript" if transcript else "caption",
                    )
                )

        missing_info: list[ProvenanceEntry] = []
        if not transcript and not article_text and not image_paths:
            missing_info.append(
                ProvenanceEntry(
                    text="No transcript or keyframes available yet; upload screenshots or paste notes to enrich.",
                    provenance="extracted_fact",
                )
            )

        return ExtractedCapsule(
            category=category,
            subcategory=subcategory,
            extraction_depth=extraction_depth,
            title=resolved_title,
            summary=summary,
            key_points=key_points,
            missing_info=missing_info,
            tags=list(dict.fromkeys(tags)),
            confidence=0.82 if (has_text or image_paths) else 0.55,
            needs_review=not (has_text or image_paths),
        )


class OllamaAIProvider:
    """Local Ollama provider supporting native multimodal models (e.g. qwen3.5:4b, gemma4:e4b)."""

    def __init__(self, base_url: str | None = None, model: str | None = None):
        self.base_url = (base_url or settings.ai_base_url).rstrip("/")
        self.model_name = model or settings.ai_model

    def extract(
        self,
        *,
        title: str | None,
        caption: str | None,
        transcript: str | None,
        article_text: str | None,
        personal_notes: str | None,
        platform: str,
        image_paths: list[Path],
    ) -> ExtractedCapsule:
        encoded_images: list[str] = []
        for img_path in image_paths[:4]:
            if img_path.exists():
                encoded_images.append(base64.b64encode(img_path.read_bytes()).decode("ascii"))

        user_prompt = _build_user_prompt(
            title, caption, transcript, article_text, personal_notes, platform, len(encoded_images)
        )
        user_msg: dict[str, Any] = {"role": "user", "content": user_prompt}
        if encoded_images:
            user_msg["images"] = encoded_images

        last_err: Exception | None = None
        for attempt in range(2):
            payload: dict[str, Any] = {
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    user_msg,
                ],
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.1},
            }
            if "qwen3" in self.model_name.lower():
                payload["think"] = False
            try:
                resp = httpx.post(f"{self.base_url}/api/chat", json=payload, timeout=120.0)
                resp.raise_for_status()
                content = resp.json().get("message", {}).get("content", "")
                return _parse_json_response(content)
            except Exception as exc:
                last_err = exc
                if attempt == 0:
                    user_msg["content"] = user_prompt + "\n\nIMPORTANT: Return strictly valid JSON matching the schema."
        raise RuntimeError(f"Ollama extraction failed after retries: {last_err}")


class OpenAICompatibleAIProvider:
    """Works with Google AI Studio Gemini OpenAI endpoint, Groq, OpenRouter (:free), or local MLX server."""

    def __init__(self, base_url: str | None = None, api_key: str | None = None, model: str | None = None):
        self.base_url = (base_url or settings.ai_base_url).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.ai_api_key
        self.model_name = model or settings.ai_model

    def extract(
        self,
        *,
        title: str | None,
        caption: str | None,
        transcript: str | None,
        article_text: str | None,
        personal_notes: str | None,
        platform: str,
        image_paths: list[Path],
    ) -> ExtractedCapsule:
        user_prompt = _build_user_prompt(
            title, caption, transcript, article_text, personal_notes, platform, min(len(image_paths), 4)
        )
        content_parts: list[dict[str, Any]] = [{"type": "text", "text": user_prompt}]
        for img_path in image_paths[:4]:
            if img_path.exists():
                b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
                content_parts.append(
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}
                )

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": self.model_name,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": content_parts if len(content_parts) > 1 else user_prompt},
            ],
        }
        resp = httpx.post(f"{self.base_url}/chat/completions", headers=headers, json=payload, timeout=120.0)
        resp.raise_for_status()
        raw_content = resp.json()["choices"][0]["message"]["content"]
        return _parse_json_response(raw_content)


def get_ai_provider() -> AIProvider:
    name = settings.ai_provider.strip().lower()
    if name == "ollama":
        return OllamaAIProvider()
    if name == "openai_compatible":
        return OpenAICompatibleAIProvider()
    return MockAIProvider()
