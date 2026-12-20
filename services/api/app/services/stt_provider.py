from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import httpx

from app.core.config import settings
from app.services.runtime_config import get_effective_stt_config


@dataclass
class STTResult:
    full_text: str
    segments: list[dict[str, Any]] = field(default_factory=list)
    language: str = "en"
    speech_detected: bool = True
    model_used: str = "mock"


class STTProvider(Protocol):
    def transcribe(self, audio_path: Path) -> STTResult: ...


class MockSTTProvider:
    def transcribe(self, audio_path: Path) -> STTResult:
        return STTResult(
            full_text="",
            segments=[],
            language="en",
            speech_detected=False,
            model_used="mock",
        )


class MLXWhisperProvider:
    def transcribe(self, audio_path: Path) -> STTResult:
        import mlx_whisper  # type: ignore

        result = mlx_whisper.transcribe(
            str(audio_path),
            path_or_hf_repo=settings.stt_model,
            language="en",
        )
        text = (result.get("text") or "").strip()
        raw_segs = result.get("segments") or []
        segments = [
            {
                "start": round(float(s.get("start", 0.0)), 2),
                "end": round(float(s.get("end", 0.0)), 2),
                "text": str(s.get("text", "")).strip(),
            }
            for s in raw_segs
            if str(s.get("text", "")).strip()
        ]
        # Treat very short/empty output (e.g. background music only) as no speech detected
        speech_detected = len(text.split()) >= 4
        return STTResult(
            full_text=text if speech_detected else "",
            segments=segments if speech_detected else [],
            language="en",
            speech_detected=speech_detected,
            model_used=settings.stt_model,
        )


class ParakeetMLXProvider:
    def transcribe(self, audio_path: Path) -> STTResult:
        from parakeet_mlx import from_pretrained  # type: ignore

        model = from_pretrained(settings.stt_model or "mlx-community/parakeet-tdt-0.6b-v2")
        out = model.transcribe(str(audio_path))
        text = (getattr(out, "text", "") or "").strip()
        speech_detected = len(text.split()) >= 4
        return STTResult(
            full_text=text if speech_detected else "",
            segments=[],
            language="en",
            speech_detected=speech_detected,
            model_used=settings.stt_model or "parakeet-tdt-0.6b-v2",
        )


class GroqSTTProvider:
    def transcribe(self, audio_path: Path) -> STTResult:
        if not settings.stt_api_key:
            raise RuntimeError("STT_API_KEY is required for groq STT provider")
        with audio_path.open("rb") as f:
            resp = httpx.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {settings.stt_api_key}"},
                files={"file": (audio_path.name, f, "audio/wav")},
                data={
                    "model": settings.stt_model or "whisper-large-v3-turbo",
                    "language": "en",
                    "response_format": "verbose_json",
                },
                timeout=60.0,
            )
            resp.raise_for_status()
            payload = resp.json()
        text = (payload.get("text") or "").strip()
        segments = [
            {
                "start": round(float(s.get("start", 0.0)), 2),
                "end": round(float(s.get("end", 0.0)), 2),
                "text": str(s.get("text", "")).strip(),
            }
            for s in payload.get("segments", [])
            if str(s.get("text", "")).strip()
        ]
        speech_detected = len(text.split()) >= 4
        return STTResult(
            full_text=text if speech_detected else "",
            segments=segments if speech_detected else [],
            language="en",
            speech_detected=speech_detected,
            model_used=f"groq:{settings.stt_model or 'whisper-large-v3-turbo'}",
        )


def get_stt_provider(db=None) -> STTProvider:
    cfg = get_effective_stt_config(db)
    name = cfg["stt_provider"].strip().lower()
    if name == "mlx_whisper":
        return MLXWhisperProvider()
    if name == "parakeet_mlx":
        return ParakeetMLXProvider()
    if name == "groq":
        return GroqSTTProvider()
    return MockSTTProvider()
