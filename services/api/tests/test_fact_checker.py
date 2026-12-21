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


def test_fact_check_progress_callback_emits_steps(monkeypatch) -> None:
    from types import SimpleNamespace

    monkeypatch.setattr(
        fact_checker,
        "get_effective_ai_config",
        lambda db: {"ai_provider": "mock", "ai_model": "mock-v1"},
    )
    monkeypatch.setattr(
        fact_checker,
        "gather_multi_source_evidence",
        lambda claim_text, category: _sample_sources(),
    )
    fake_item = SimpleNamespace(
        id="item-1",
        original_title="Hydration & Sleep",
        original_caption="",
        transcript=None,
        knowledge=SimpleNamespace(
            category="fitness",
            title="Hydration & Sleep",
            summary="Drinking water supports cognitive focus.",
            key_points_json='[{"text": "Mild dehydration reduces focus by 10 percent."}]',
        ),
    )

    events: list[tuple[str, int, int]] = []
    report = fact_checker.run_fact_check_for_item(
        None,
        fake_item,  # type: ignore[arg-type]
        on_progress=lambda r: events.append((r.stage, r.completed_claims, r.total_claims)),
    )
    assert report.status == "completed"
    assert report.total_claims == 1
    assert ("verifying", 0, 1) in events


def test_active_fact_checks_endpoint_filters_running(client: TestClient, monkeypatch) -> None:
    from app.core.config import settings

    setup = client.post(
        "/api/auth/setup",
        json={"username": "tester", "password": "password123", "display_name": "Tester"},
    )
    token = setup.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/api/items",
        headers=headers,
        json={"title": "Running check item", "personal_notes": "Creatine helps strength."},
    ).json()["item"]
    item_id = created["id"]

    # Force background path for this test with a no-op thread launcher
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(
        "app.api.routes.items.start_fact_check_background",
        lambda *args, **kwargs: None,
    )

    started = client.post(f"/api/items/{item_id}/fact-check?background=true", headers=headers)
    assert started.status_code == 200
    assert started.json()["knowledge"]["fact_check"]["status"] == "running"

    active = client.get("/api/fact-checks/active", headers=headers)
    assert active.status_code == 200
    rows = active.json()
    assert len(rows) == 1
    assert rows[0]["item_id"] == item_id
    assert rows[0]["status"] == "running"
