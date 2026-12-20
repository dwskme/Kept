from __future__ import annotations


def test_first_admin_setup_friend_isolation_and_zero_content_usage(client):
    # 1. Initially needs setup
    st = client.get("/api/auth/status").json()
    assert st["needs_setup"] is True

    # 2. Setup first Admin account
    setup = client.post(
        "/api/auth/setup",
        json={"username": "owner", "password": "secret-password-1", "display_name": "Owner"},
    )
    assert setup.status_code == 200
    admin_tok = setup.json()["access_token"]
    assert setup.json()["user"]["role"] == "admin"
    admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

    # Unauthenticated requests now fail with 401
    assert client.get("/api/items").status_code == 401

    # 3. Self-signup is disabled by default
    reg_fail = client.post(
        "/api/auth/register",
        json={"username": "friend1", "password": "friend-password-1"},
    )
    assert reg_fail.status_code == 403

    # 4. Admin creates a friend account
    friend_res = client.post(
        "/api/admin/users",
        headers=admin_hdr,
        json={"username": "friend1", "password": "friend-password-1", "display_name": "Alex"},
    )
    assert friend_res.status_code == 201
    assert friend_res.json()["role"] == "member"

    # Friend logs in
    login = client.post(
        "/api/auth/login",
        json={"username": "friend1", "password": "friend-password-1"},
    )
    assert login.status_code == 200
    friend_tok = login.json()["access_token"]
    friend_hdr = {"Authorization": f"Bearer {friend_tok}"}

    # Friend cannot access admin endpoints
    assert client.get("/api/admin/usage", headers=friend_hdr).status_code == 403

    # 5. Strict per-user isolation: Admin & Friend save the exact same Reel URL
    url = "https://www.instagram.com/reel/SHARED001/"
    a_item = client.post(
        "/api/items",
        headers=admin_hdr,
        json={"url": url, "title": "Owner Secret Note", "personal_notes": "Private to owner", "enqueue_processing": False},
    ).json()["item"]
    f_item = client.post(
        "/api/items",
        headers=friend_hdr,
        json={"url": url, "title": "Alex Secret Note", "personal_notes": "Private to Alex", "enqueue_processing": True},
    ).json()["item"]

    assert a_item["id"] != f_item["id"]
    assert len(client.get("/api/items", headers=admin_hdr).json()) == 1
    assert len(client.get("/api/items", headers=friend_hdr).json()) == 1

    # Neither can fetch or delete the other's item
    assert client.get(f"/api/items/{f_item['id']}", headers=admin_hdr).status_code == 404
    assert client.get(f"/api/items/{a_item['id']}", headers=friend_hdr).status_code == 404
    assert client.delete(f"/api/items/{a_item['id']}", headers=friend_hdr).status_code == 404

    # 6. Zero-content Admin usage telemetry: shows counts & storage ONLY, never titles/notes/URLs
    usage_resp = client.get("/api/admin/usage", headers=admin_hdr)
    assert usage_resp.status_code == 200
    usage_text = usage_resp.text
    assert "Alex Secret Note" not in usage_text
    assert "Private to Alex" not in usage_text
    assert "SHARED001" not in usage_text

    usage = usage_resp.json()
    alex_stats = next(u for u in usage["users"] if u["username"] == "friend1")
    assert alex_stats["total_items"] == 1
    assert alex_stats["queued_jobs"] == 1

    # 7. Admin can toggle allow_signup on and another friend can self-register
    client.patch("/api/settings", headers=admin_hdr, json={"allow_signup": "true"})
    reg_ok = client.post(
        "/api/auth/register",
        json={"username": "friend2", "password": "friend-password-2", "display_name": "Sam"},
    )
    assert reg_ok.status_code == 201
    assert reg_ok.json()["user"]["role"] == "member"


def test_change_password_and_login_rate_limit(client):
    setup = client.post(
        "/api/auth/setup",
        json={"username": "admin1", "password": "old-password-1"},
    ).json()
    hdr = {"Authorization": f"Bearer {setup['access_token']}"}

    # Wrong current password rejected
    bad = client.post(
        "/api/auth/change-password",
        headers=hdr,
        json={"current_password": "wrong", "new_password": "new-password-2"},
    )
    assert bad.status_code == 400

    # Correct change succeeds and works for login
    ok = client.post(
        "/api/auth/change-password",
        headers=hdr,
        json={"current_password": "old-password-1", "new_password": "new-password-2"},
    )
    assert ok.status_code == 200
    assert client.post("/api/auth/login", json={"username": "admin1", "password": "new-password-2"}).status_code == 200

    # 10 failed logins trigger 429 rate limit
    for _ in range(10):
        client.post("/api/auth/login", json={"username": "admin1", "password": "bad"})
    limited = client.post("/api/auth/login", json={"username": "admin1", "password": "bad"})
    assert limited.status_code == 429
