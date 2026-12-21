from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from urllib.parse import parse_qs, quote, unquote, urlparse

import httpx

from app.schemas.api import FactCheckSource
from app.services.product_verifier import BLOCKED_DOMAINS

HEALTH_SCIENCE_RE = re.compile(
    r"\b(health|fitness|nutrition|protein|creatine|vitamin|sleep|muscle|study|studies|"
    r"research|trial|meta-analysis|doctor|clinical|disease|brain|cortisol|dopamine|calories|"
    r"percent|%|\d+\s*(?:mg|g|ml|hrs|hours|minutes))\b",
    re.IGNORECASE,
)


def _extract_domain(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower().removeprefix("www.")
    except Exception:
        return ""


def _is_reputable_url(url: str) -> bool:
    host = _extract_domain(url)
    return bool(host) and not any(host == d or host.endswith(f".{d}") for d in BLOCKED_DOMAINS)


def _strip_html(text: str) -> str:
    return unescape(re.sub(r"<[^>]+>", " ", text or "")).strip()


def _search_duckduckgo(query: str) -> list[FactCheckSource]:
    out: list[FactCheckSource] = []
    try:
        with httpx.Client(timeout=5.0, follow_redirects=True) as client:
            resp = client.get(
                "https://html.duckduckgo.com/html/",
                params={"q": query},
                headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"},
            )
            if resp.status_code >= 400:
                return out
            links = re.findall(
                r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                resp.text,
                re.DOTALL,
            )
            snippets = re.findall(
                r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>',
                resp.text,
                re.DOTALL,
            )
            for idx, (raw_href, raw_title) in enumerate(links[:6]):
                url = raw_href
                if "uddg=" in raw_href:
                    qs = parse_qs(urlparse(raw_href).query)
                    if qs.get("uddg"):
                        url = unquote(qs["uddg"][0])
                if not url.startswith("http") or not _is_reputable_url(url):
                    continue
                snippet = _strip_html(snippets[idx]) if idx < len(snippets) else ""
                out.append(
                    FactCheckSource(
                        title=_strip_html(raw_title)[:160] or _extract_domain(url),
                        url=url,
                        domain=_extract_domain(url),
                        source_type="web",
                        snippet=snippet[:280],
                    )
                )
                if len(out) >= 3:
                    break
    except Exception:
        pass
    return out


def _search_wikipedia(query: str) -> list[FactCheckSource]:
    out: list[FactCheckSource] = []
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(
                "https://en.wikipedia.org/w/api.php",
                params={"action": "query", "list": "search", "srsearch": query, "srlimit": 2, "format": "json"},
                headers={"User-Agent": "KeptFactChecker/1.0"},
            )
            if resp.status_code >= 400:
                return out
            for hit in resp.json().get("query", {}).get("search", [])[:2]:
                title = str(hit.get("title") or "").strip()
                if not title:
                    continue
                url = f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"
                out.append(
                    FactCheckSource(
                        title=f"Wikipedia: {title}",
                        url=url,
                        domain="en.wikipedia.org",
                        source_type="wikipedia",
                        snippet=_strip_html(str(hit.get("snippet") or ""))[:280],
                    )
                )
    except Exception:
        pass
    return out


def _search_pubmed(query: str) -> list[FactCheckSource]:
    out: list[FactCheckSource] = []
    try:
        with httpx.Client(timeout=5.0) as client:
            esearch = client.get(
                "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
                params={"db": "pubmed", "term": query, "retmode": "json", "retmax": 2},
            )
            if esearch.status_code >= 400:
                return out
            ids = esearch.json().get("esearchresult", {}).get("idlist", [])[:2]
            if not ids:
                return out
            esummary = client.get(
                "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi",
                params={"db": "pubmed", "id": ",".join(ids), "retmode": "json"},
            )
            if esummary.status_code >= 400:
                return out
            result = esummary.json().get("result", {})
            for pmid in ids:
                doc = result.get(pmid)
                if not isinstance(doc, dict):
                    continue
                title = str(doc.get("title") or "").strip()
                journal = str(doc.get("fulljournalname") or doc.get("source") or "PubMed").strip()
                pubdate = str(doc.get("pubdate") or "").strip()
                out.append(
                    FactCheckSource(
                        title=title[:160] or f"PubMed #{pmid}",
                        url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                        domain="pubmed.ncbi.nlm.nih.gov",
                        source_type="pubmed",
                        snippet=f"{journal} ({pubdate})".strip(),
                    )
                )
    except Exception:
        pass
    return out


def _search_crossref(query: str) -> list[FactCheckSource]:
    out: list[FactCheckSource] = []
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(
                "https://api.crossref.org/works",
                params={"query": query, "rows": 2},
                headers={"User-Agent": "KeptFactChecker/1.0 (mailto:local@kept.app)"},
            )
            if resp.status_code >= 400:
                return out
            for item in resp.json().get("message", {}).get("items", [])[:2]:
                titles = item.get("title") or []
                title = str(titles[0]).strip() if titles else ""
                url = str(item.get("URL") or "").strip()
                if not url or not title:
                    continue
                container = (item.get("container-title") or ["Academic Paper"])[0]
                out.append(
                    FactCheckSource(
                        title=title[:160],
                        url=url,
                        domain=_extract_domain(url) or "doi.org",
                        source_type="crossref",
                        snippet=str(container)[:200],
                    )
                )
    except Exception:
        pass
    return out


def gather_multi_source_evidence(claim_text: str, category: str) -> list[FactCheckSource]:
    """Query keyless web, Wikipedia, and (when relevant) PubMed/Crossref concurrently."""
    use_academic = category in {"fitness", "learning", "habits"} or bool(HEALTH_SCIENCE_RE.search(claim_text))
    tasks = [_search_duckduckgo, _search_wikipedia]
    if use_academic:
        tasks.extend([_search_pubmed, _search_crossref])

    seen_urls: set[str] = set()
    sources: list[FactCheckSource] = []
    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        for batch in pool.map(lambda fn: fn(claim_text), tasks):
            for src in batch:
                if src.url not in seen_urls:
                    seen_urls.add(src.url)
                    sources.append(src)
    return sources[:8]
