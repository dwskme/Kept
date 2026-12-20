from __future__ import annotations

import io
import zipfile


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_capture_normalize_and_dedupe(client):
    r1 = client.post(
        "/api/items",
        json={
            "url": "https://www.instagram.com/reel/ABC123xyz/?igsh=tracking123&utm_source=ig",
            "title": "One-touch passing triangle drill",
            "category": "football",
            "subcategory": "passing_drills",
            "tags": ["soccer", "first_touch"],
            "enqueue_processing": False,
        },
    )
    assert r1.status_code == 201
    d1 = r1.json()
    assert d1["duplicate_of_id"] is None
    assert d1["already_exists"] is False
    assert d1["item"]["platform"] == "instagram"
    assert d1["item"]["platform_item_id"] == "ABC123xyz"
    assert "igsh=tracking123" in d1["item"]["original_url"]
    assert "igsh" not in d1["item"]["normalized_url"]

    # Same reel with different tracking params -> returns existing item & merges new tags/notes
    r2 = client.post(
        "/api/items",
        json={
            "url": "https://instagram.com/reels/ABC123xyz/?utm_medium=copy_link",
            "tags": ["wall_pass"],
            "personal_notes": "Great body angle",
            "enqueue_processing": False,
        },
    )
    assert r2.status_code == 201
    d2 = r2.json()
    assert d2["already_exists"] is True
    assert d2["duplicate_of_id"] == d1["item"]["id"]
    assert d2["item"]["id"] == d1["item"]["id"]
    assert "wall_pass" in d2["item"]["tags"]
    assert "Great body angle" in d2["item"]["personal_notes"]
    assert len(client.get("/api/items").json()) == 1


def test_suggest_categories_and_tags(client):
    client.post(
        "/api/items",
        json={
            "title": "Rondo warm-up",
            "category": "football",
            "subcategory": "passing_drills",
            "tags": ["rondo", "warmup"],
            "enqueue_processing": False,
        },
    )
    res = client.post(
        "/api/suggest",
        json={
            "title": "Shooting finishing drill in the box",
            "notes": "Focus on striking through the ball",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["suggested_category"] == "football"
    assert data["suggested_subcategory"] == "shooting"
    assert "shooting" in data["suggested_tags"]
    assert "football" in data["existing_categories"]
    assert "rondo" in data["existing_tags"]


def test_fts5_search_and_filters(client):
    r1 = client.post(
        "/api/items",
        json={
            "title": "Creamy Garlic Pasta",
            "category": "recipe",
            "subcategory": "quick_meal",
            "personal_notes": "Use freshly grated parmesan and pasta water.",
            "tags": ["pasta", "dinner"],
            "enqueue_processing": False,
        },
    )
    assert r1.status_code == 201
    pasta_id = r1.json()["item"]["id"]

    r2 = client.post(
        "/api/items",
        json={
            "title": "Driven Low Shot Technique",
            "category": "football",
            "subcategory": "shooting",
            "personal_notes": "Lock ankle, plant foot beside ball.",
            "tags": ["shooting", "drills"],
            "enqueue_processing": False,
        },
    )
    assert r2.status_code == 201

    # Full-text search matches personal notes & title
    res = client.get("/api/items", params={"q": "parmesan"})
    assert res.status_code == 200
    assert [it["id"] for it in res.json()] == [pasta_id]

    # Dynamic category + subcategory filter
    cats = client.get("/api/categories").json()["categories"]
    cat_names = {c["name"] for c in cats}
    assert {"recipe", "football"}.issubset(cat_names)

    fb = client.get("/api/items", params={"category": "football", "subcategory": "shooting"}).json()
    assert len(fb) == 1
    assert fb[0]["title"] == "Driven Low Shot Technique"


def test_asset_upload_graph_and_obsidian_export(client):
    i1 = client.post(
        "/api/items",
        json={
            "title": "Passing Drill 1",
            "category": "football",
            "subcategory": "passing_drills",
            "tags": ["football", "passing"],
            "enqueue_processing": False,
        },
    ).json()["item"]

    i2 = client.post(
        "/api/items",
        json={
            "title": "Shooting Progression",
            "category": "football",
            "subcategory": "shooting",
            "tags": ["football"],
            "enqueue_processing": False,
        },
    ).json()["item"]

    # Upload a keyframe screenshot
    up = client.post(
        f"/api/items/{i1['id']}/assets",
        files={"file": ("drill.png", b"\x89PNG\r\n\x1a\nfakeimagebytes", "image/png")},
        data={"asset_type": "keyframe", "caption": "Body angle on reception"},
    )
    assert up.status_code == 201
    asset_url = up.json()["url"]
    assert client.get(asset_url).status_code == 200

    # Link items in knowledge graph
    lnk = client.post(
        "/api/links",
        json={
            "source_item_id": i1["id"],
            "target_item_id": i2["id"],
            "relation_type": "builds_on",
            "note": "Progress from passing triangle to finishing",
        },
    )
    assert lnk.status_code == 201

    graph = client.get("/api/graph").json()
    node_types = {n["node_type"] for n in graph["nodes"]}
    assert {"item", "category", "subcategory", "tag"}.issubset(node_types)
    assert any(e["edge_type"] == "builds_on" for e in graph["edges"])

    # Obsidian Markdown preview + ZIP vault export
    md = client.get(f"/api/items/{i1['id']}/markdown").text
    assert "[[Category/football]]" in md
    assert "[[Category/football/passing_drills]]" in md
    assert "builds_on" in md

    zres = client.get("/api/export/obsidian")
    assert zres.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zres.content)) as zf:
        names = zf.namelist()
        assert "Home.md" in names
        assert "Category/football.md" in names
        assert any(n.startswith("Items/") and n.endswith(".md") for n in names)
        assert any(n.startswith("assets/") for n in names)

def test_spa_fallback_serving(client):
    from app.main import WEB_BUILD_DIR

    if WEB_BUILD_DIR.exists():
        r_root = client.get("/")
        assert r_root.status_code == 200
        assert "Kept" in r_root.text
        r_graph = client.get("/graph")
        assert r_graph.status_code == 200
        assert "Kept" in r_graph.text
    r_missing_api = client.get("/api/does-not-exist")
    assert r_missing_api.status_code == 404


def test_runtime_settings_patch_and_models(client, monkeypatch):
    monkeypatch.setattr(
        "app.main.list_available_ollama_models",
        lambda: [{"name": "gemma3:4b", "size_bytes": 3300000000}, {"name": "qwen3.5:4b", "size_bytes": 3400000000}],
    )
    res = client.patch(
        "/api/settings",
        json={
            "ai_provider": "ollama",
            "ai_model": "qwen3.5:4b",
            "master_prompt_notes": "Prefer concise bullet points.",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ai_provider"] == "ollama"
    assert body["ai_model"] == "qwen3.5:4b"
    assert body["master_prompt_notes"] == "Prefer concise bullet points."

    models_res = client.get("/api/models")
    assert models_res.status_code == 200
    mdata = models_res.json()
    assert mdata["active_ai_model"] == "qwen3.5:4b"
    assert [m["name"] for m in mdata["ollama_models"]] == ["gemma3:4b", "qwen3.5:4b"]


def test_collections_rename_auto_and_related_items(client):
    i1 = client.post(
        "/api/items",
        json={
            "title": "One-touch passing triangle",
            "category": "football",
            "subcategory": "passing_drills",
            "tags": ["soccer", "passing"],
            "enqueue_processing": False,
        },
    ).json()["item"]
    i2 = client.post(
        "/api/items",
        json={
            "title": "Wall pass combinations",
            "category": "football",
            "subcategory": "passing_drills",
            "tags": ["passing"],
            "enqueue_processing": False,
        },
    ).json()["item"]
    client.post(
        "/api/items",
        json={
            "title": "Garlic butter pasta",
            "category": "recipe",
            "tags": ["pasta"],
            "enqueue_processing": False,
        },
    )

    # Auto-organize boards by category
    auto = client.post("/api/collections/auto")
    assert auto.status_code == 200
    adata = auto.json()
    assert adata["created"] == 2
    fb_col = next(c for c in adata["collections"] if c["name"] == "Football")
    assert fb_col["item_count"] == 2

    # Inline rename board
    ren = client.patch(f"/api/collections/{fb_col['id']}", json={"name": "Soccer Drills"})
    assert ren.status_code == 200
    assert ren.json()["name"] == "Soccer Drills"

    # Related items (YouTube Up Next rail) ranks same category/subcategory first
    rel = client.get(f"/api/items/{i1['id']}/related")
    assert rel.status_code == 200
    rdata = rel.json()
    assert len(rdata) >= 1
    assert rdata[0]["id"] == i2["id"]
