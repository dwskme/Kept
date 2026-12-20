from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.auth import get_current_user
from app.db.session import get_db
from app.models.entities import Item, ItemLink, User
from app.schemas.api import GraphEdge, GraphNode, GraphResponse, ItemLinkCreateIn, ItemLinkOut

router = APIRouter(prefix="/api", tags=["graph"])


@router.post("/links", response_model=ItemLinkOut, status_code=status.HTTP_201_CREATED)
def create_link(
    payload: ItemLinkCreateIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ItemLinkOut:
    if payload.source_item_id == payload.target_item_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot link an item to itself")
    src = db.query(Item).filter(Item.id == payload.source_item_id, Item.owner_id == current_user.id).first()
    tgt = db.query(Item).filter(Item.id == payload.target_item_id, Item.owner_id == current_user.id).first()
    if not src or not tgt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source or target item not found")

    existing = (
        db.query(ItemLink)
        .filter(
            ItemLink.source_item_id == payload.source_item_id,
            ItemLink.target_item_id == payload.target_item_id,
            ItemLink.relation_type == payload.relation_type,
        )
        .first()
    )
    if existing:
        return ItemLinkOut(
            id=existing.id,
            source_item_id=existing.source_item_id,
            target_item_id=existing.target_item_id,
            relation_type=existing.relation_type,
            note=existing.note,
            target_title=(tgt.knowledge.title if tgt.knowledge else None) or tgt.original_title,
            created_at=existing.created_at,
        )

    link = ItemLink(
        source_item_id=payload.source_item_id,
        target_item_id=payload.target_item_id,
        relation_type=payload.relation_type,
        note=payload.note,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return ItemLinkOut(
        id=link.id,
        source_item_id=link.source_item_id,
        target_item_id=link.target_item_id,
        relation_type=link.relation_type,
        note=link.note,
        target_title=(tgt.knowledge.title if tgt.knowledge else None) or tgt.original_title,
        created_at=link.created_at,
    )


@router.delete("/links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_link(
    link_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    link = db.get(ItemLink, link_id)
    if not link:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Link not found")
    src = db.query(Item).filter(Item.id == link.source_item_id, Item.owner_id == current_user.id).first()
    if not src:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Link not found")
    db.delete(link)
    db.commit()


@router.get("/graph", response_model=GraphResponse)
def get_knowledge_graph(
    include_tags: bool = Query(default=True),
    category: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GraphResponse:
    """Return an Obsidian-style interconnected knowledge graph scoped strictly to the current user."""
    items = (
        db.query(Item)
        .filter(Item.owner_id == current_user.id)
        .options(joinedload(Item.knowledge), joinedload(Item.tags))
        .all()
    )

    if category:
        items = [it for it in items if (it.knowledge.category if it.knowledge else "misc") == category]

    nodes_map: dict[str, GraphNode] = {}
    edges: list[GraphEdge] = []
    included_item_ids: set[str] = set()

    for item in items:
        included_item_ids.add(item.id)
        cat = item.knowledge.category if item.knowledge else "misc"
        sub = item.knowledge.subcategory if item.knowledge else None
        title = (
            (item.knowledge.title if item.knowledge and item.knowledge.title else None)
            or item.original_title
            or item.original_url
            or "Untitled"
        )

        item_node_id = f"item:{item.id}"
        nodes_map[item_node_id] = GraphNode(
            id=item_node_id,
            label=title[:48],
            node_type="item",
            category=cat,
            item_id=item.id,
        )

        cat_node_id = f"cat:{cat}"
        if cat_node_id not in nodes_map:
            nodes_map[cat_node_id] = GraphNode(id=cat_node_id, label=cat, node_type="category", category=cat, count=0)
        nodes_map[cat_node_id].count += 1

        if sub:
            sub_node_id = f"sub:{cat}/{sub}"
            if sub_node_id not in nodes_map:
                nodes_map[sub_node_id] = GraphNode(
                    id=sub_node_id, label=sub, node_type="subcategory", category=cat, count=0
                )
                edges.append(GraphEdge(source=cat_node_id, target=sub_node_id, edge_type="has_subcategory"))
            nodes_map[sub_node_id].count += 1
            edges.append(GraphEdge(source=sub_node_id, target=item_node_id, edge_type="in_subcategory"))
        else:
            edges.append(GraphEdge(source=cat_node_id, target=item_node_id, edge_type="in_category"))

        if include_tags:
            for tag in item.tags:
                tag_node_id = f"tag:{tag.name}"
                if tag_node_id not in nodes_map:
                    nodes_map[tag_node_id] = GraphNode(id=tag_node_id, label=f"#{tag.name}", node_type="tag", count=0)
                nodes_map[tag_node_id].count += 1
                edges.append(GraphEdge(source=item_node_id, target=tag_node_id, edge_type="tagged"))

    links = db.query(ItemLink).all()
    for lnk in links:
        if lnk.source_item_id in included_item_ids and lnk.target_item_id in included_item_ids:
            edges.append(
                GraphEdge(
                    source=f"item:{lnk.source_item_id}",
                    target=f"item:{lnk.target_item_id}",
                    edge_type=lnk.relation_type,
                )
            )

    return GraphResponse(nodes=list(nodes_map.values()), edges=edges)
