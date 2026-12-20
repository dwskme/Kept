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
