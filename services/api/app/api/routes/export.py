from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session, joinedload

from app.core.auth import get_current_user
from app.db.session import get_db
from app.models.entities import Collection, Item, User
from app.services.export_obsidian import build_obsidian_vault_zip, render_item_markdown

router = APIRouter(prefix="/api", tags=["export"])


@router.get("/items/{item_id}/markdown")
def export_item_markdown(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    item = db.query(Item).filter(Item.id == item_id, Item.owner_id == current_user.id).first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    md = render_item_markdown(db, item)
    return Response(content=md, media_type="text/markdown; charset=utf-8")


@router.get("/export/obsidian")
def export_obsidian_vault(
    item_id: str | None = Query(default=None),
    collection_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    query = (
        db.query(Item)
        .filter(Item.owner_id == current_user.id)
        .options(
            joinedload(Item.knowledge),
            joinedload(Item.tags),
            joinedload(Item.collections),
            joinedload(Item.assets),
            joinedload(Item.transcript),
        )
    )
    if item_id:
        items = query.filter(Item.id == item_id).all()
        if not items:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
        filename = f"kept-item-{item_id[:8]}-obsidian.zip"
    elif collection_id:
        col = (
            db.query(Collection)
            .filter(Collection.id == collection_id, Collection.owner_id == current_user.id)
            .first()
        )
        if not col:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
        items = query.filter(Item.collections.any(Collection.id == collection_id)).all()
        filename = f"kept-collection-{collection_id[:8]}-obsidian.zip"
    else:
        items = query.all()
        filename = "kept-library-obsidian.zip"

    zip_bytes = build_obsidian_vault_zip(db, items)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
