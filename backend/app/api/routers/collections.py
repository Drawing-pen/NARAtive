import logging

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routers.images import _picture
from app.api.schemas import ChapterOut, CharactersOut, CollectionIn, CollectionOut, RelevanceIn, RelevanceOut, WholeBookOut, WholeCharactersMergeOut, WholeSummaryOut
from app.core.security import get_current_user, has_tier, require_tier
from app.db.database import get_db
from app.db.models import Collection, Document, User
from app.services import collection_relevance
from app.services import rating as rating_service
from app.services import collections as service
from app.services import whole_book, whole_characters, whole_summary

router = APIRouter(prefix="/collections", tags=["collections"])


def _own_collection(db: Session, user: User, collection_id: int) -> Collection:
    col = db.get(Collection, collection_id)
    if not col or col.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Koleksi tidak ditemukan.")
    return col


def _card_rating(db: Session, user: User, col: Collection) -> tuple[str | None, str | None]:
    if not has_tier(user, "high"):
        return None, None
    docs = list(db.scalars(select(Document).where(Document.collection_id == col.id)))
    if not docs or any(d.status != "done" for d in docs):
        return None, None
    merged = rating_service.combined(db, [d.id for d in docs])
    return merged["rating"], merged["age_range"]


def _out(db: Session, col: Collection, user: User) -> CollectionOut:
    rating, age = _card_rating(db, user, col)
    return CollectionOut(id=col.id, name=col.name, document_ids=service.member_ids(db, col.id), rating=rating, age_range=age)


def _set_members(db: Session, user: User, col: Collection, ids: list[int]) -> None:
    if len(set(ids)) != len(ids):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Satu e-book tidak bisa dimasukkan dua kali.")
    docs = {d.id: d for d in db.scalars(select(Document).where(Document.id.in_(ids), Document.user_id == user.id))}
    if len(docs) != len(ids):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ada e-book yang tidak ditemukan.")
    for old in db.scalars(select(Document).where(Document.collection_id == col.id)):
        if old.id not in docs:
            old.collection_id = None
    for position, doc_id in enumerate(ids):
        docs[doc_id].collection_id = col.id
        docs[doc_id].position = position


@router.get("", response_model=list[CollectionOut])
def list_collections(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cols = db.scalars(
        select(Collection).where(Collection.user_id == user.id).order_by(Collection.created_at.desc(), Collection.id.desc())
    ).all()
    return [_out(db, c, user) for c in cols]


@router.get("/{collection_id}/whole", response_model=WholeBookOut)
def whole(collection_id: int, user: User = Depends(require_tier("high")), db: Session = Depends(get_db)):
    return whole_book.build(db, _own_collection(db, user, collection_id))


@router.get("/{collection_id}/whole/export")
def whole_export(collection_id: int, user: User = Depends(require_tier("high")), db: Session = Depends(get_db)):
    col = _own_collection(db, user, collection_id)
    try:
        pdf = whole_book.export_pdf(db, col)
    except HTTPException:
        raise
    except Exception:
        logging.getLogger("uvicorn.error").exception("Gagal menyusun PDF Buku Utuh %s", collection_id)
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Gagal menyusun PDF. Coba lagi.")
    safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in col.name).strip()[:80] or "hasil"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="NARAtive - {safe}.pdf"'})


@router.get("/{collection_id}/whole/characters", response_model=CharactersOut)
def whole_characters_list(collection_id: int, user: User = Depends(require_tier("high")), db: Session = Depends(get_db)):
    return whole_characters.build(db, _own_collection(db, user, collection_id))


@router.get("/{collection_id}/whole/characters/merge", response_model=WholeCharactersMergeOut)
def whole_characters_merge_status(collection_id: int, user: User = Depends(require_tier("high")), db: Session = Depends(get_db)):
    return whole_characters.merge_status(db, _own_collection(db, user, collection_id))


@router.post("/{collection_id}/whole/characters/merge", response_model=WholeCharactersMergeOut, status_code=status.HTTP_202_ACCEPTED)
def whole_characters_merge_start(collection_id: int, user: User = Depends(require_tier("high")), db: Session = Depends(get_db)):
    col = _own_collection(db, user, collection_id)
    whole_characters.ensure_ready(whole_characters._parts(db, col))
    if not whole_characters.character_ai.available():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, whole_characters.NO_AI)
    if col.characters_merge_status != "running":
        col.characters_merge_status = "running"
        db.commit()
        whole_characters.start_merge(col.id)
    db.refresh(col)
    return whole_characters.merge_status(db, col)


@router.get("/{collection_id}/whole/chapters", response_model=list[ChapterOut])
def whole_chapters(collection_id: int, user: User = Depends(require_tier("high")), db: Session = Depends(get_db)):
    return whole_characters.chapters(db, _own_collection(db, user, collection_id))


@router.get("/{collection_id}/whole/characters/{character_id}/photo")
def whole_character_photo(collection_id: int, character_id: int, user: User = Depends(require_tier("high")), db: Session = Depends(get_db)):
    return _picture(whole_characters.photo_path(db, _own_collection(db, user, collection_id), character_id))


@router.get("/{collection_id}/whole/summary", response_model=WholeSummaryOut)
def whole_summary_status(collection_id: int, user: User = Depends(require_tier("high")), db: Session = Depends(get_db)):
    return whole_summary.status_of(db, _own_collection(db, user, collection_id))


@router.post("/{collection_id}/whole/summary", response_model=WholeSummaryOut, status_code=status.HTTP_202_ACCEPTED)
def whole_summary_create(collection_id: int, user: User = Depends(require_tier("high")), db: Session = Depends(get_db)):
    col = _own_collection(db, user, collection_id)
    parts = whole_summary.parts_of(db, col.id)
    unfinished = [p.title for p in parts if p.status != "done"]
    if unfinished:
        raise HTTPException(status.HTTP_409_CONFLICT, whole_book.NOT_DONE + ", ".join(unfinished) + ".")
    missing = [p.title for p in parts if not whole_summary.has_summary(p)]
    if missing:
        raise HTTPException(status.HTTP_409_CONFLICT, whole_summary.MISSING + ", ".join(missing) + ".")
    if not whole_summary.configured():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Layanan rangkuman belum diatur di server (GEMINI_API_KEY kosong).")
    if col.summary_status != "running":
        col.summary_status = "running"
        db.commit()
        whole_summary.start(col.id)
    return whole_summary.status_of(db, col)


@router.post("/relevance", response_model=RelevanceOut)
def relevance(body: RelevanceIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ids = list(dict.fromkeys(body.document_ids))
    if len(ids) < 2:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Pilih minimal 2 buku untuk diperiksa.")
    anchor_id = body.anchor_id if body.anchor_id is not None else ids[0]
    if anchor_id not in ids:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Buku acuan harus salah satu buku yang dipilih.")
    docs = {d.id: d for d in db.scalars(select(Document).where(Document.id.in_(ids), Document.user_id == user.id))}
    if len(docs) != len(ids):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ada e-book yang tidak ditemukan.")
    return collection_relevance.check(db, [docs[i] for i in ids], docs[anchor_id])


@router.post("", response_model=CollectionOut, status_code=status.HTTP_201_CREATED)
def create_collection(body: CollectionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    col = Collection(user_id=user.id, name=body.name)
    db.add(col)
    db.flush()
    _set_members(db, user, col, body.document_ids)
    db.flush()
    service.prune_empty(db, user.id)
    db.commit()
    return _out(db, col, user)


@router.put("/{collection_id}", response_model=CollectionOut)
def update_collection(collection_id: int, body: CollectionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    col = _own_collection(db, user, collection_id)
    col.name = body.name
    _set_members(db, user, col, body.document_ids)
    db.flush()
    service.prune_empty(db, user.id)
    db.commit()
    return _out(db, col, user)


@router.delete("/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collection(collection_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Bubarkan koleksi; e-book di dalamnya tetap ada."""
    col = _own_collection(db, user, collection_id)
    for doc in db.scalars(select(Document).where(Document.collection_id == col.id)):
        doc.collection_id = None
    db.flush()
    db.delete(col)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
