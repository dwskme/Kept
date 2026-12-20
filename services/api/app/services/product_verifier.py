from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlparse

import httpx

BLOCKED_DOMAINS = {
    "facebook.com",
    "instagram.com",
    "tiktok.com",
    "pinterest.com",
    "youtube.com",
    "youtu.be",
    "twitter.com",
    "x.com",
    "reddit.com",
    "duckduckgo.com",
}

URL_PATTERN = re.compile(r"https?://[^\s<>\"')]+")


def _is_usable_product_url(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower().removeprefix("www.")
        return bool(host) and not any(host == d or host.endswith(f".{d}") for d in BLOCKED_DOMAINS)
    except Exception:
        return False


def _verify_http_reachable(url: str) -> bool:
    if not _is_usable_product_url(url):
        return False
    try:
        with httpx.Client(timeout=4.0, follow_redirects=True) as client:
            resp = client.head(url, headers={"User-Agent": "KeptVerifier/1.0"})
            if resp.status_code == 405:
                resp = client.get(url, headers={"User-Agent": "KeptVerifier/1.0"})
            return resp.status_code < 400
    except Exception:
        return False


def _search_duckduckgo_official_url(product_name: str) -> str | None:
    try:
        with httpx.Client(timeout=5.0, follow_redirects=True) as client:
            resp = client.get(
                "https://html.duckduckgo.com/html/",
                params={"q": f"{product_name} official website"},
                headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"},
            )
            if resp.status_code >= 400:
                return None
            # Extract uddg= redirect targets or direct hrefs
            matches = re.findall(r'href="([^"]+)"', resp.text)
            for raw in matches:
                candidate = raw
                if "uddg=" in raw:
                    qs = parse_qs(urlparse(raw).query)
                    if qs.get("uddg"):
                        candidate = unquote(qs["uddg"][0])
                if (
                    candidate.startswith("http")
                    and _is_usable_product_url(candidate)
                    and _verify_http_reachable(candidate)
                ):
                    return candidate
    except Exception:
        pass
    return None


def verify_products(mentioned: list[dict], source_text: str = "") -> list[dict]:
    """Verify mentioned product/tool links using caption URLs or live DuckDuckGo + HTTP check."""
    caption_urls = [u for u in URL_PATTERN.findall(source_text or "") if _is_usable_product_url(u)]
    verified_list: list[dict] = []

    for prod in mentioned[:5]:
        name = str(prod.get("name") or "").strip()
        if not name:
            continue
        desc = str(prod.get("description") or "").strip()
        raw_url = str(prod.get("url") or "").strip() or None
        name_slug = re.sub(r"[^a-z0-9]", "", name.lower())

        chosen_url: str | None = None
        is_verified = False

        # 1. Prefer matching URL found directly in the source caption/notes
        for cu in caption_urls:
            if name_slug and name_slug in cu.lower().replace("-", "") and _verify_http_reachable(cu):
                chosen_url = cu
                is_verified = True
                break

        # 2. If LLM gave a URL from context, verify it reaches HTTP < 400
        if not is_verified and raw_url and raw_url.startswith("http") and _verify_http_reachable(raw_url):
            chosen_url = raw_url
            is_verified = True

        # 3. Otherwise look up official link via DuckDuckGo & verify HTTP < 400
        if not is_verified:
            found = _search_duckduckgo_official_url(name)
            if found:
                chosen_url = found
                is_verified = True

        verified_list.append(
            {
                "name": name,
                "description": desc,
                "url": chosen_url if is_verified else None,
                "verified": is_verified,
            }
        )

    return verified_list
