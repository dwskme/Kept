from __future__ import annotations

import hashlib
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import trafilatura
from bs4 import BeautifulSoup

from app.core.config import settings


@dataclass
class SourceInspectionResult:
    availability: str = "available"
    reason: str | None = None
    title: str | None = None
    caption: str | None = None
    creator: str | None = None
    thumbnail_url: str | None = None
    transcript_text: str | None = None
    transcript_segments: list[dict[str, Any]] = field(default_factory=list)
    local_video_path: Path | None = None
    local_thumbnail_path: Path | None = None
    extracted_article_text: str | None = None


def classify_fetch_error(err_msg: str) -> tuple[str, bool]:
    """Map an error string to (availability_state, is_transient_retryable)."""
    low = err_msg.lower()
    if any(k in low for k in ("login", "sign in", "cookies", "authentication")):
        return "login_required", False
    if any(k in low for k in ("private", "restricted", "unavailable in your country", "age-restricted")):
        return "private_or_restricted", False
    if any(k in low for k in ("removed", "deleted", "404", "not found", "does not exist")):
        return "removed_or_deleted", False
    if any(k in low for k in ("429", "rate limit", "too many requests", "blocked", "403", "challenge")):
        return "blocked_or_rate_limited", True
    if any(k in low for k in ("timeout", "timed out", "connection", "dns", "network")):
        return "network_error", True
    return "unknown", True


def _fetch_oembed(platform: str, url: str) -> dict[str, Any]:
    endpoints = {
        "youtube": f"https://www.youtube.com/oembed?url={url}&format=json",
        "instagram": f"https://graph.facebook.com/v25.0/instagram_oembed?url={url}",
        "tiktok": f"https://www.tiktok.com/oembed?url={url}",
    }
    ep = endpoints.get(platform)
    if not ep:
        return {}
    try:
        with httpx.Client(timeout=10.0, follow_redirects=True) as client:
            resp = client.get(ep, headers={"User-Agent": "KeptPersonalLibrary/0.1"})
            if resp.status_code == 200:
                return resp.json()
    except Exception:
        pass
    return {}


def _fetch_youtube_transcript(video_id: str) -> tuple[str | None, list[dict[str, Any]]]:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi

        api = YouTubeTranscriptApi()
        fetched = api.fetch(video_id, languages=["en", "en-US", "en-GB"])
        segments = []
        texts = []
        for entry in fetched:
            text = getattr(entry, "text", None) or (entry.get("text") if isinstance(entry, dict) else "")
            start = float(getattr(entry, "start", 0.0) if not isinstance(entry, dict) else entry.get("start", 0.0))
            dur = float(getattr(entry, "duration", 0.0) if not isinstance(entry, dict) else entry.get("duration", 0.0))
            if text:
                segments.append({"start": round(start, 2), "end": round(start + dur, 2), "text": text.strip()})
                texts.append(text.strip())
        if texts:
            return " ".join(texts), segments
    except Exception:
        pass
    return None, []


def _fetch_web_article(url: str) -> SourceInspectionResult:
    result = SourceInspectionResult()
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            resp = client.get(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Kept/0.1"})
            if resp.status_code == 404:
                result.availability = "removed_or_deleted"
                result.reason = "HTTP 404 Not Found"
                return result
            if resp.status_code in (401, 403):
                result.availability = "blocked_or_rate_limited"
                result.reason = f"HTTP {resp.status_code}"
                return result
            resp.raise_for_status()
            html = resp.text
    except Exception as exc:
        avail, _ = classify_fetch_error(str(exc))
        result.availability = avail
        result.reason = str(exc)[:300]
        return result

    soup = BeautifulSoup(html, "html.parser")
    og_title = soup.find("meta", property="og:title")
    og_desc = soup.find("meta", property="og:description")
    og_img = soup.find("meta", property="og:image")
    if og_title and og_title.get("content"):
        result.title = str(og_title["content"]).strip()
    elif soup.title and soup.title.string:
        result.title = soup.title.string.strip()
    if og_desc and og_desc.get("content"):
        result.caption = str(og_desc["content"]).strip()
    if og_img and og_img.get("content"):
        result.thumbnail_url = str(og_img["content"]).strip()

    extracted = trafilatura.extract(html, include_comments=False, include_tables=True)
    if extracted:
        result.extracted_article_text = extracted.strip()
    return result


def _fetch_with_ytdlp(
    url: str,
    work_dir: Path,
    download_media: bool,
    audio_only: bool = False,
    max_seconds: int = 240,
) -> tuple[dict[str, Any], Path | None, str | None]:
    """Best-effort public fetch via yt-dlp without bypassing logins or DRM."""
    try:
        import yt_dlp
    except ImportError:
        return {}, None, "yt-dlp not installed"

    work_dir.mkdir(parents=True, exist_ok=True)
    outtmpl = str(work_dir / "media.%(ext)s")
    fmt = (
        "bestaudio[ext=m4a]/bestaudio/mp4[height<=480]/best[height<=480]"
        if audio_only
        else "mp4[height<=720]/best[height<=720]/best"
    )
    ydl_opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "outtmpl": outtmpl,
        "format": fmt,
        "max_filesize": settings.max_upload_mb * 1024 * 1024,
        "socket_timeout": 15,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if not isinstance(info, dict):
                return {}, None, "Unexpected yt-dlp metadata"

            duration = info.get("duration")
            if download_media and duration and max_seconds and float(duration) > max_seconds:
                return (
                    info,
                    None,
                    f"Skipped media download: video is {int(duration)}s (limit {max_seconds}s)",
                )

            video_path = None
            if download_media:
                ydl.download([url])
                for candidate in work_dir.glob("media.*"):
                    if candidate.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov", ".m4a", ".mp3"}:
                        video_path = candidate
                        break
            return info, video_path, None
    except Exception as exc:
        return {}, None, str(exc)[:400]


def inspect_source(
    platform: str,
    url: str,
    platform_item_id: str | None,
    preservation_mode: str,
    work_dir: Path,
    max_video_seconds: int = 240,
) -> SourceInspectionResult:
    """Inspect a source URL and collect permitted public metadata/media."""
    if platform == "web":
        return _fetch_web_article(url)

    result = SourceInspectionResult()
    oembed = _fetch_oembed(platform, url)
    if oembed:
        result.title = oembed.get("title") or result.title
        result.creator = oembed.get("author_name") or result.creator
        result.thumbnail_url = oembed.get("thumbnail_url") or result.thumbnail_url

    if platform == "youtube" and platform_item_id:
        t_text, t_segs = _fetch_youtube_transcript(platform_item_id)
        if t_text:
            result.transcript_text = t_text
            result.transcript_segments = t_segs

    # Download media only when needed; use lightweight audio-only when cover exists in knowledge_capsule mode
    need_video = preservation_mode in {"visual_snapshot", "knowledge_capsule", "offline_archive"}
    if platform == "youtube" and result.transcript_text and preservation_mode == "knowledge_capsule":
        need_video = False
    audio_only = preservation_mode == "knowledge_capsule" and bool(result.thumbnail_url)

    info, video_path, ytdlp_err = _fetch_with_ytdlp(
        url,
        work_dir,
        download_media=need_video,
        audio_only=audio_only,
        max_seconds=max_video_seconds,
    )
    if info:
        result.title = info.get("title") or result.title
        result.caption = info.get("description") or result.caption
        result.creator = info.get("uploader") or info.get("channel") or result.creator
        result.thumbnail_url = info.get("thumbnail") or result.thumbnail_url
        result.local_video_path = video_path
        result.availability = "available"
    elif ytdlp_err and not oembed and not result.transcript_text:
        avail, _ = classify_fetch_error(ytdlp_err)
        result.availability = avail
        result.reason = ytdlp_err
    elif ytdlp_err:
        # We got partial metadata (oEmbed or transcript), so keep available with a note
        result.reason = f"Partial fetch (media stream unavailable): {ytdlp_err[:200]}"

    # Best-effort download thumbnail image locally so it persists even if source disappears
    if result.thumbnail_url:
        try:
            with httpx.Client(timeout=10.0, follow_redirects=True) as client:
                img_resp = client.get(result.thumbnail_url)
                if img_resp.status_code == 200 and img_resp.headers.get("content-type", "").startswith("image/"):
                    work_dir.mkdir(parents=True, exist_ok=True)
                    thumb_path = work_dir / "thumbnail.jpg"
                    thumb_path.write_bytes(img_resp.content)
                    result.local_thumbnail_path = thumb_path
        except Exception:
            pass

    return result


def extract_audio_ffmpeg(video_path: Path, output_wav: Path) -> Path | None:
    """Extract 16kHz mono WAV audio using FFmpeg. Returns None if video has no audio stream."""
    if not shutil.which("ffmpeg"):
        return None
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "16000",
        "-ac",
        "1",
        str(output_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode == 0 and output_wav.exists() and output_wav.stat().st_size > 1000:
        return output_wav
    return None


def extract_keyframes_ffmpeg(
    video_path: Path,
    output_dir: Path,
    max_frames: int | None = None,
) -> list[tuple[Path, float]]:
    """Extract scene-change keyframes (falling back to uniform sampling) via FFmpeg, downscaled to <=1024px wide."""
    if not shutil.which("ffmpeg"):
        return []
    limit = max_frames or settings.max_frames_per_item
    output_dir.mkdir(parents=True, exist_ok=True)

    # First try scene-change detection
    pattern = str(output_dir / "frame_%03d.jpg")
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-vf",
        "select='gt(scene,0.28)',scale='min(1024,iw)':-2",
        "-vsync",
        "vfr",
        "-frames:v",
        str(limit),
        "-q:v",
        "4",
        pattern,
    ]
    subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    frames = sorted(output_dir.glob("frame_*.jpg"))

    # Fallback: uniform 1 frame every 4 seconds if scene-change produced fewer than 2 frames
    if len(frames) < 2:
        for f in frames:
            f.unlink(missing_ok=True)
        cmd_fallback = [
            "ffmpeg",
            "-y",
            "-i",
            str(video_path),
            "-vf",
            "fps=0.25,scale='min(1024,iw)':-2",
            "-frames:v",
            str(limit),
            "-q:v",
            "4",
            pattern,
        ]
        subprocess.run(cmd_fallback, capture_output=True, text=True, timeout=120)
        frames = sorted(output_dir.glob("frame_*.jpg"))

    # Deduplicate identical frames by SHA-256 hash
    unique: list[tuple[Path, float]] = []
    seen_hashes: set[str] = set()
    for idx, fpath in enumerate(frames):
        digest = hashlib.sha256(fpath.read_bytes()).hexdigest()
        if digest in seen_hashes:
            fpath.unlink(missing_ok=True)
            continue
        seen_hashes.add(digest)
        unique.append((fpath, float(idx * 4)))
    return unique
