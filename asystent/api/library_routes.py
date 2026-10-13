"""API lokalnej biblioteki: notatki, kontakty i pozostałe wpisy bez kont zewnętrznych."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..services import library
from .deps import get_db, require_session

router = APIRouter(prefix="/api/library", tags=["biblioteka"], dependencies=[Depends(require_session)])


class ItemIn(BaseModel):
    kind: str
    title: str = Field(min_length=1, max_length=300)
    body: str = ""
    extra: dict = {}


class ItemPatch(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    body: str | None = None
    extra: dict | None = None


def _run(fn):
    try:
        return fn()
    except library.LibraryError as error:
        raise HTTPException(422, str(error)) from error


@router.get("")
def list_items(kind: str, db: Session = Depends(get_db)) -> list[dict]:
    return _run(lambda: library.items(db, kind))


@router.get("/search")
def search(q: str, db: Session = Depends(get_db)) -> dict:
    return {"hits": _run(lambda: library.search(db, q))}


@router.post("")
def create_item(body: ItemIn, db: Session = Depends(get_db)) -> dict:
    return _run(lambda: library.save(db, body.kind, body.title, body.body, body.extra))


@router.patch("/{item_id}")
def update_item(item_id: int, body: ItemPatch, db: Session = Depends(get_db)) -> dict:
    row = db.get(library.LibraryItem, item_id)
    if row is None or row.deleted_at is not None:
        raise HTTPException(404, "nie ma takiego wpisu")
    return _run(lambda: library.save(db, row.kind, body.title if body.title is not None else row.title, body.body if body.body is not None else row.body, body.extra if body.extra is not None else row.extra, item_id))


@router.delete("/{item_id}")
def delete_item(item_id: int, db: Session = Depends(get_db)) -> dict:
    _run(lambda: library.remove(db, item_id))
    return {"deleted": item_id}
