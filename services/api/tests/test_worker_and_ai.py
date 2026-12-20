from __future__ import annotations

from app.services.media_pipeline import SourceInspectionResult, classify_fetch_error


def test_error_classification():
    assert classify_fetch_error("HTTP Error 404: Video removed") == ("removed_or_deleted", False)
    assert classify_fetch_error("Please sign in to view this reel") == ("login_required", False)
    assert classify_fetch_error("This account is private") == ("private_or_restricted", False)
    assert classify_fetch_error("HTTP 429 Too Many Requests") == ("blocked_or_rate_limited", True)
    assert classify_fetch_error("Connection timed out") == ("network_error", True)


def test_worker_visual_only_football_drill(client, monkeypatch):
    # Simulate a visual-only football passing reel with caption and no speech
    monkeypatch.setattr(
        "app.workers.job_worker.inspect_source",
        lambda **_kwargs: SourceInspectionResult(
            availability="available",
            title="Quick one-touch passing triangle drill",
            caption="Soccer passing drill for first touch under pressure #football",
            creator="@coach_drills",
        ),
    )

    cap = client.post(
        "/api/items",
        json={
            "url": "https://www.instagram.com/reel/DRILL001/",
            "enqueue_processing": True,
        },
    ).json()
    item_id = cap["item"]["id"]
    assert cap["enqueued_job_id"] is not None

    run = client.post("/api/jobs/run-next").json()
    assert run["processed"] is True

    detail = client.get(f"/api/items/{item_id}").json()
    assert detail["processing_status"] == "completed"
    assert detail["knowledge"]["category"] == "football"
    assert detail["knowledge"]["subcategory"] == "passing_drills"
    assert detail["knowledge"]["extraction_depth"] == "visual_tag_only"
    assert "football" in detail["tags"]


def test_worker_unavailable_source_and_user_edit_preservation(client, monkeypatch):
    # Simulate a private/login-gated Reel
    monkeypatch.setattr(
        "app.workers.job_worker.inspect_source",
        lambda **_kwargs: SourceInspectionResult(
            availability="login_required",
            reason="Instagram requires login for this reel",
        ),
    )

    cap = client.post(
        "/api/items",
        json={
            "url": "https://www.instagram.com/reel/PRIVATE99/",
            "personal_notes": "My own note about this recipe",
            "enqueue_processing": True,
        },
    ).json()
    item_id = cap["item"]["id"]

    client.post("/api/jobs/run-next")
    detail = client.get(f"/api/items/{item_id}").json()
    assert detail["source_availability"] == "login_required"
    assert detail["processing_status"] == "completed_with_warnings"
    assert detail["review_status"] == "needs_review"

    # User edits the knowledge capsule manually
    client.patch(
        f"/api/items/{item_id}",
        json={
            "knowledge": {
                "title": "User Approved Pasta Recipe",
                "category": "recipe",
                "summary": "My verified summary",
            }
        },
    )

    # Re-process should NEVER overwrite user-edited capsule or personal notes
    client.post(f"/api/items/{item_id}/process")
    client.post("/api/jobs/run-next")

    after = client.get(f"/api/items/{item_id}").json()
    assert after["knowledge"]["title"] == "User Approved Pasta Recipe"
    assert after["knowledge"]["user_edited"] is True
    assert after["personal_notes"] == "My own note about this recipe"

    # Inbox surfaces items needing review / unavailable
    inbox = client.get("/api/inbox").json()
    assert inbox["counts"]["unavailable"] >= 1


def test_relay_poller_ingests_and_acknowledges(client, monkeypatch):
    deleted_urls: list[str] = []

    class FakeResp:
        def __init__(self, status_code=200, payload=None):
            self.status_code = status_code
            self._payload = payload or {}

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

        def json(self):
            return self._payload

    class FakeClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def get(self, url, **_kwargs):
            assert url == "https://relay.example.workers.dev/pending"
            return FakeResp(
                200,
                {
                    "items": [
                        {
                            "id": "rel-1",
                            "url": "https://www.instagram.com/reel/RELAY123/?igsh=xyz",
                            "notes": "Saved from iPhone while Mac asleep",
                            "tags": ["mobile", "football"],
                        }
                    ]
                },
            )

        def delete(self, url, **_kwargs):
            deleted_urls.append(url)
            return FakeResp(204)

    monkeypatch.setattr("app.workers.relay_poller.httpx.Client", FakeClient)
    from app.core.config import settings

    old_url = settings.capture_relay_url
    old_tok = settings.capture_relay_token
    settings.capture_relay_url = "https://relay.example.workers.dev"
    settings.capture_relay_token = "secret-token"
    try:
        res = client.post("/api/relay/sync")
        assert res.status_code == 200
        assert res.json()["ingested"] == 1
        assert deleted_urls == ["https://relay.example.workers.dev/pending/rel-1"]

        items = client.get("/api/items").json()
        assert len(items) == 1
        assert items[0]["platform"] == "instagram"
        assert items[0]["processing_status"] == "queued"
    finally:
        settings.capture_relay_url = old_url
        settings.capture_relay_token = old_tok
