from __future__ import annotations

from fastapi.testclient import TestClient

from app.schemas.api import FactCheckSource
from app.services import fact_checker


def _sample_sources() -> list[FactCheckSource]:
    return [
        FactCheckSource(
            title="Wikipedia: Creatine",
            url="https://en.wikipedia.org/wiki/Creatine",
            domain="en.wikipedia.org",
            source_type="wikipedia",
            snippet="Creatine supplementation increases intramuscular phosphocreatine stores.",
        ),
        FactCheckSource(
            title="International Society of Sports Nutrition position stand",
            url="https://pubmed.ncbi.nlm.nih.gov/28615996/",
            domain="pubmed.ncbi.nlm.nih.gov",
            source_type="pubmed",
            snippet="Journal of the International Society of Sports Nutrition (2017)",
        ),
    ]


def test_fact_check_routes_and_recheck(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(
        fact_checker,
        "gather_multi_source_evidence",
        lambda claim_text, category: _sample_sources(),
    )

    created = client.post(
        "/api/items",
        json={
            "title": "Creatine daily dosing",
            "personal_notes": "Taking 5g of creatine monohydrate daily improves strength output.",
            "tags": ["fitness"],
        },
    ).json()["item"]
    item_id = created["id"]

    # Seed knowledge with a verifiable claim
    client.patch(
        f"/api/items/{item_id}",
        json={
            "knowledge": {
                "title": "Creatine daily dosing",
                "category": "fitness",
                "summary": "Taking 5g of creatine monohydrate daily improves strength output.",
            }
        },
    )

    resp = client.post(f"/api/items/{item_id}/fact-check")
    assert resp.status_code == 200
    fc = resp.json()["knowledge"]["fact_check"]
    assert fc["status"] == "completed"
    assert fc["summary_counts"]["supported"] == 1
    assert len(fc["claims"]) == 1
    claim_id = fc["claims"][0]["id"]
    assert len(fc["claims"][0]["sources"]) == 2

    recheck = client.post(f"/api/items/{item_id}/fact-check/{claim_id}/recheck")
    assert recheck.status_code == 200
    assert recheck.json()["knowledge"]["fact_check"]["claims"][0]["id"] == claim_id


def test_fact_check_no_claims_for_fashion_post(client: TestClient) -> None:
    created = client.post(
        "/api/items",
        json={"title": "Neutral autumn outfit", "personal_notes": "Beige trench coat and loafers."},
    ).json()["item"]
    item_id = created["id"]

    client.patch(
        f"/api/items/{item_id}",
        json={
            "knowledge": {
                "title": "Neutral autumn outfit",
                "category": "fashion",
                "summary": "Pair a beige trench coat with brown leather loafers.",
            }
        },
    )

    resp = client.post(f"/api/items/{item_id}/fact-check")
    assert resp.status_code == 200
    fc = resp.json()["knowledge"]["fact_check"]
    assert fc["status"] == "no_claims"
    assert fc["claims"] == []


def test_fact_check_ollama_offline_preserves_sources(monkeypatch) -> None:
    monkeypatch.setattr(
        fact_checker,
        "gather_multi_source_evidence",
        lambda claim_text, category: _sample_sources(),
    )

    def _raise_offline(*args, **kwargs):
        raise fact_checker.AIOfflineError("Connection refused")

    monkeypatch.setattr(fact_checker, "_call_llm_json", _raise_offline)

    claim, was_offline = fact_checker.verify_single_claim(
        "Creatine improves high-intensity exercise performance.",
        "fitness",
        {"ai_provider": "ollama", "ai_model": "qwen3.5:4b"},
    )
    assert was_offline is True
    assert claim.verdict == "insufficient_evidence"
    assert len(claim.sources) == 2
    assert "offline" in claim.explanation.lower()


def test_fact_check_strips_hallucinated_urls(monkeypatch) -> None:
    monkeypatch.setattr(
        fact_checker,
        "gather_multi_source_evidence",
        lambda claim_text, category: _sample_sources(),
    )
    monkeypatch.setattr(
        fact_checker,
        "_call_llm_json",
        lambda cfg, sys_p, usr_p: {
            "verdict": "supported",
            "confidence": 0.92,
            "explanation": "Confirmed by PubMed and Wikipedia.",
            "cited_urls": [
                "https://pubmed.ncbi.nlm.nih.gov/28615996/",
                "https://invented-fake-journal.example.com/study",
            ],
        },
    )

    claim, was_offline = fact_checker.verify_single_claim(
        "Creatine improves strength.",
        "fitness",
        {"ai_provider": "ollama", "ai_model": "qwen3.5:4b"},
    )
    assert was_offline is False
    assert claim.verdict == "supported"
    urls = [s.url for s in claim.sources]
    assert "https://pubmed.ncbi.nlm.nih.gov/28615996/" in urls
    assert "https://invented-fake-journal.example.com/study" not in urls
