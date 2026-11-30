from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models import Document, Paragraph
from app.ml.analyzer import AGE_RANGES, DIMENSION_LABEL, THRESHOLDS, explain, rate

NOTE = "Bahasa kasar ditampilkan sebagai informasi dan tidak dihitung dalam rating maupun persentase konten dewasa."
ORDER = ("violence", "sexual", "profanity")


def _counts(db: Session, ids: list[int]) -> tuple[int, dict, int]:
    base = select(func.count()).select_from(Paragraph).where(Paragraph.document_id.in_(ids))
    total = db.scalar(base) or 0
    hits = {d: db.scalar(base.where(getattr(Paragraph, d) >= THRESHOLDS[d])) or 0 for d in ORDER}
    adult = db.scalar(base.where(or_(Paragraph.sexual >= THRESHOLDS["sexual"], Paragraph.violence >= THRESHOLDS["violence"]))) or 0
    return total, hits, adult


def combined(db: Session, ids: list[int]) -> dict:
    """Rincian rating dari seluruh paragraf beberapa dokumen sekaligus (Buku Utuh, R44)."""
    total, hits, adult = _counts(db, ids)
    result = _describe(total, hits)
    result["adult_percent"] = round(100 * adult / max(total, 1), 1)
    result["paragraph_total"] = total
    return result


def breakdown(db: Session, doc: Document) -> dict:
    total, hits, _ = _counts(db, [doc.id])
    return _describe(total, hits)


def _describe(total: int, hits: dict) -> dict:
    pct = {d: round(100 * hits[d] / max(total, 1), 1) for d in ORDER}
    rating = rate(pct, hits, total)
    return {
        "rating": rating,
        "age_range": AGE_RANGES[rating],
        "dimensions": [
            {"key": d, "label": DIMENSION_LABEL[d], "percent": pct[d], "paragraphs": hits[d], "threshold": THRESHOLDS[d]} for d in ORDER
        ],
        "reasons": explain(pct, hits, total),
        "note": NOTE,
    }
