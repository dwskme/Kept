from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.security import verify_auth_token
from app.db.session import get_db
from app.models.entities import Collection, Item
from app.schemas.api import CollectionCreateIn, CollectionOut, CollectionUpdateIn
from app.services.serializers import _pick_thumbnail_url

router = APIRouter(prefix="/api/collections", tags=["collections"], dependencies=[Depends(verify_auth_token)])


def _serialize_collection(col: Collection) -> CollectionOut:
    thumbs: list[str] = []
    for item in col.items:
        t = _pick_thumbnail_url(item)
        if t:
            thumbs.append(t)
        if len(thumbs) >= 4:
            break
    return CollectionOut(
        id=col.id,
        name=col.name,
        description=col.description,
        color=col.color,
        item_count=len(col.items),
        preview_thumbnails=thumbs,
        created_at=col.created_at,
    )


@router.get("", response_model=list[CollectionOut])
def list_collections(db: Session = Depends(get_db)) -> list[CollectionOut]:
    cols = (
        db.query(Collection)
        .options(joinedload(Collection.items).joinedload(Item.assets))
        .order_by(Collection.name)
        .all()
    )
    return [_serialize_collection(c) for c in cols]


@router.post("", response_model=CollectionOut, status_code=status.HTTP_201_CREATED)
def create_collection(payload: CollectionCreateIn, db: Session = Depends(get_db)) -> CollectionOut:
    existing = db.query(Collection).filter(Collection.name == payload.name.strip()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Collection already exists")
    col = Collection(name=payload.name.strip(), description=payload.description, color=payload.color)
    db.add(col)
    db.commit()
    db.refresh(col)
    return _serialize_collection(col)


@router.patch("/{collection_id}", response_model=CollectionOut)
def update_collection(
    collection_id: str, payload: CollectionUpdateIn, db: Session = Depends(get_db)
) -> CollectionOut:
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    if payload.name is not None:
        cleaned = payload.name.strip()
        conflict = db.query(Collection).filter(Collection.name == cleaned, Collection.id != collection_id).first()
        if conflict:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Collection name already exists")
        col.name = cleaned
    if payload.description is not None:
        col.description = payload.description
    if payload.color is not None:
        col.color = payload.color
    db.commit()
    db.refresh(col)
    return _serialize_collection(col)


@router.post("/auto")
def auto_organize_collections(db: Session = Depends(get_db)) -> dict:
    """Auto-create boards from non-misc categories and group matching items into them."""
    items = (
        db.query(Item)
        .options(joinedload(Item.knowledge), joinedload(Item.collections), joinedload(Item.assets))
        .all()
    )
    existing_cols = {c.name.lower(): c for c in db.query(Collection).all()}
    created = 0
    updated = 0

    for item in items:
        cat = (item.knowledge.category if item.knowledge else "misc") or "misc"
        if cat == "misc":
            continue
        board_name = cat.replace("_", " ").title()
        col = existing_cols.get(board_name.lower())
        if not col:
            col = Collection(name=board_name, description=f"Auto-organized {board_name} saves")
            db.add(col)
            db.flush()
            existing_cols[board_name.lower()] = col
            created += 1
        if col not in item.collections:
            item.collections.append(col)
            updated += 1

    db.commit()
    all_cols = (
        db.query(Collection)
        .options(joinedload(Collection.items).joinedload(Item.assets))
        .order_by(Collection.name)
        .all()
    )
    return {
        "created": created,
        "updated": updated,
        "collections": [_serialize_collection(c) for c in all_cols],
    }


@router.post("/{collection_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def add_item_to_collection(collection_id: str, item_id: str, db: Session = Depends(get_db)) -> None:
    col = db.get(Collection, collection_id)
    item = db.get(Item, item_id)
    if not col or not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection or item not found")
    if item not in col.items:
        col.items.append(item)
        db.commit()


@router.delete("/{collection_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_item_from_collection(collection_id: str, item_id: str, db: Session = Depends(get_db)) -> None:
    col = db.get(Collection, collection_id)
    item = db.get(Item, item_id)
    if not col or not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection or item not found")
    if item in col.items:
        col.items.remove(item)
        db.commit()


@router.delete("/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collection(collection_id: str, db: Session = Depends(get_db)) -> None:
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    db.delete(col)
    db.commit()
