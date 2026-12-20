from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import verify_auth_token
from app.db.session import get_db
from app.models.entities import Collection, Item
from app.schemas.api import CollectionCreateIn, CollectionOut

router = APIRouter(prefix="/api/collections", tags=["collections"], dependencies=[Depends(verify_auth_token)])


@router.get("", response_model=list[CollectionOut])
def list_collections(db: Session = Depends(get_db)) -> list[CollectionOut]:
    cols = db.query(Collection).order_by(Collection.name).all()
    return [
        CollectionOut(
            id=c.id,
            name=c.name,
            description=c.description,
            color=c.color,
            item_count=len(c.items),
            created_at=c.created_at,
        )
        for c in cols
    ]


@router.post("", response_model=CollectionOut, status_code=status.HTTP_201_CREATED)
def create_collection(payload: CollectionCreateIn, db: Session = Depends(get_db)) -> CollectionOut:
    existing = db.query(Collection).filter(Collection.name == payload.name.strip()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Collection already exists")
    col = Collection(name=payload.name.strip(), description=payload.description, color=payload.color)
    db.add(col)
    db.commit()
    db.refresh(col)
    return CollectionOut(
        id=col.id,
        name=col.name,
        description=col.description,
        color=col.color,
        item_count=0,
        created_at=col.created_at,
    )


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
