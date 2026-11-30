from types import SimpleNamespace

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Chapter, Collection, Document, Paragraph
from app.ml.analyzer import AGE_RANGES
from app.services import rating as rating_service
from app.services.export import build_pdf

NOT_DONE = "Buku Utuh bisa disusun setelah semua bagian selesai dianalisis. Belum selesai: "


def _heaviness(parts: list[Document]) -> float | None:
    weighted = [(p.heaviness, p.paragraph_count) for p in parts if p.heaviness is not None]
    weight = sum(count for _, count in weighted)
    if not weighted:
        return None
    if weight == 0:
        return round(sum(value for value, _ in weighted) / len(weighted), 1)
    return round(sum(value * count for value, count in weighted) / weight, 1)


def _part(position: int, doc: Document) -> dict:
    return {
        "id": doc.id, "position": position, "title": doc.title, "page_count": doc.page_count, "paragraph_count": doc.paragraph_count,
        "status": doc.status, "rating": doc.rating, "age_range": AGE_RANGES.get(doc.rating or ""), "adult_percent": doc.pct_adult,
        "heaviness": doc.heaviness,
    }


def build(db: Session, col: Collection) -> dict:
    """Hasil gabungan semua bagian seri (R44): dihitung dari skor paragraf yang sudah ada, tanpa AI dan tanpa kuota."""
    parts = list(db.scalars(select(Document).where(Document.collection_id == col.id).order_by(Document.position, Document.id)))
    unfinished = [p.title for p in parts if p.status != "done"]
    if unfinished:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            NOT_DONE + ", ".join(unfinished) + ".",
        )
    ids = [p.id for p in parts]
    merged = rating_service.combined(db, ids)
    chapters = db.scalar(select(func.count()).select_from(Chapter).where(Chapter.document_id.in_(ids))) or 0
    return {
        "id": col.id, "name": col.name, "part_count": len(parts), "page_count": sum(p.page_count for p in parts),
        "chapter_count": chapters, "paragraph_count": merged["paragraph_total"],
        "rating": merged["rating"], "age_range": merged["age_range"], "dimensions": merged["dimensions"], "reasons": merged["reasons"],
        "note": merged["note"], "adult_percent": merged["adult_percent"], "heaviness": _heaviness(parts),
        "parts": [_part(n, p) for n, p in enumerate(parts, start=1)],
    }


def export_pdf(db: Session, col: Collection) -> bytes:
    """PDF Buku Utuh (R55): hasil gabungan dan semua bab bagian berurutan, memakai penyusun PDF satu buku."""
    from app.ml.analyzer import THRESHOLDS

    data = build(db, col)
    parts = list(db.scalars(select(Document).where(Document.collection_id == col.id).order_by(Document.position, Document.id)))
    chapters, paragraphs, number = [], [], 0
    for part in parts:
        mapping = {}
        for chapter in db.scalars(select(Chapter).where(Chapter.document_id == part.id).order_by(Chapter.number)):
            number += 1
            mapping[chapter.number] = number
            chapters.append(SimpleNamespace(number=number, title=f"{part.title}: {chapter.title}", summary=getattr(chapter, "summary", None)))
        for par in db.scalars(select(Paragraph).where(Paragraph.document_id == part.id).order_by(Paragraph.idx)):
            paragraphs.append(SimpleNamespace(
                chapter_no=mapping.get(par.chapter_no, par.chapter_no), text=par.text,
                profanity=par.profanity, sexual=par.sexual, violence=par.violence,
            ))
    dims = {d["key"]: d["percent"] for d in data["dimensions"]}
    summary = col.summary if col.summary_status == "done" and col.summary else None
    doc = SimpleNamespace(
        title=col.name, page_count=data["page_count"], rating=data["rating"], age_range=data["age_range"],
        pct_adult=data["adult_percent"], heaviness=data["heaviness"], pct_profanity=dims.get("profanity", 0),
        pct_sexual=dims.get("sexual", 0), pct_violence=dims.get("violence", 0), summary=summary,
    )
    return build_pdf(doc, chapters, paragraphs, THRESHOLDS)
