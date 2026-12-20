from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "igsh",
    "igshid",
    "fbclid",
    "gclid",
    "si",
    "feature",
    "_r",
    "_t",
    "is_from_webapp",
    "sender_device",
    "web_id",
}


@dataclass(frozen=True)
class ParsedURL:
    original_url: str
    normalized_url: str
    platform: str
    platform_item_id: str | None


def detect_platform_and_id(url: str) -> tuple[str, str | None]:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    path = parsed.path.strip("/")

    if host in {"instagram.com", "instagr.am"}:
        match = re.match(r"^(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)", path)
        return "instagram", match.group(1) if match else None

    if host in {"tiktok.com", "vm.tiktok.com", "vt.tiktok.com"}:
        match = re.search(r"/video/(\d+)", parsed.path)
        return "tiktok", match.group(1) if match else None

    if host in {"youtube.com", "youtu.be", "music.youtube.com"}:
        if host == "youtu.be" and path:
            return "youtube", path.split("/")[0]
        qs = dict(parse_qsl(parsed.query))
        if "v" in qs:
            return "youtube", qs["v"]
        match = re.match(r"^(?:shorts|embed|live)/([A-Za-z0-9_-]+)", path)
        return "youtube", match.group(1) if match else None

    return "web", None


def normalize_url(raw_url: str) -> ParsedURL:
    cleaned = raw_url.strip()
    parsed = urlparse(cleaned)
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]

    # Strip known tracking query params while preserving meaningful ones (like YouTube ?v=)
    filtered_qs = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in TRACKING_PARAMS
    ]
    filtered_qs.sort()
    path = parsed.path.rstrip("/") or "/"
    normalized = urlunparse((scheme, netloc, path, "", urlencode(filtered_qs), ""))
    platform, item_id = detect_platform_and_id(cleaned)

    return ParsedURL(
        original_url=cleaned,
        normalized_url=normalized,
        platform=platform,
        platform_item_id=item_id,
    )
