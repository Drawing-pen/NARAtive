import hashlib
import logging
import threading
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.db.models import Collection, Document
from app.services.summarizer import MAX_CHARS, _generate, configured

log = logging.getLogger("uvicorn.error")

MISSING = "Buat rangkuman tiap bagian dulu. Belum ada rangkuman: "


def parts_of(db: Session, collection_id: int) -> list[Document]:
    return list(db.scalars(select(Document).where(Document.collection_id == collection_id).order_by(Document.position, Document.id)))


def has_summary(doc: Document) -> bool:
    return bool((doc.summary or "").strip())


def is_ready(parts: list[Document]) -> bool:
    return bool(parts) and all(p.status == "done" and has_summary(p) for p in parts)


def fingerprint(parts: list[Document]) -> str:
    lines = [f"{p.id}:{hashlib.sha256((p.summary or '').encode('utf-8')).hexdigest()}" for p in parts]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def prompt(name: str, parts: list[Document]) -> str:
    joined = "\n\n".join(f"Bagian {n}: {p.summary.strip()}" for n, p in enumerate(parts, start=1))
    return (
        f"Berikut rangkuman keseluruhan tiap bagian dari buku \"{name}\", yang dipecah menjadi {len(parts)} bagian berurutan. "
        "Susun SATU rangkuman keseluruhan buku (6 sampai 10 kalimat) dalam bahasa Indonesia yang netral dan mengalir dari bagian pertama "
        "sampai terakhir, tanpa menyebut \"bagian\" satu per satu dan tanpa pembuka.\n\n"
        f"<rangkuman>\n{joined[:MAX_CHARS]}\n</rangkuman>"
    )


def status_of(db: Session, col: Collection) -> dict:
    parts = parts_of(db, col.id)
    return {
        "status": col.summary_status,
        "overall": col.summary,
        "at": col.summary_at,
        "outdated": bool(col.summary) and col.summary_basis != fingerprint(parts),
        "ready": is_ready(parts),
        "parts": [
            {"id": p.id, "position": n, "title": p.title, "status": p.status, "has_summary": has_summary(p)}
            for n, p in enumerate(parts, start=1)
        ],
    }


def run(collection_id: int) -> None:
    db = SessionLocal()
    try:
        col = db.get(Collection, collection_id)
        if col is None:
            return
        parts = parts_of(db, collection_id)
        if not is_ready(parts):
            col.summary_status = "failed"
            db.commit()
            return
        basis = fingerprint(parts)
        text = ""
        try:
            text = (_generate(prompt(col.name, parts), purpose="rangkuman buku utuh") or "").strip()
        except Exception as error:
            log.warning("Rangkuman Buku Utuh seri %s gagal: %s", collection_id, type(error).__name__)
        if text:
            col.summary, col.summary_status, col.summary_at, col.summary_basis = text, "done", datetime.utcnow(), basis
        else:
            col.summary_status = "failed"
        db.commit()
    except Exception:
        log.exception("Rangkuman Buku Utuh seri %s berhenti karena galat", collection_id)
        db.rollback()
        col = db.get(Collection, collection_id)
        if col is not None:
            col.summary_status = "failed"
            db.commit()
    finally:
        db.close()


def start(collection_id: int) -> None:
    threading.Thread(target=run, args=(collection_id,), name=f"whole-summary-{collection_id}", daemon=True).start()


def reset_stale() -> None:
    with SessionLocal() as db:
        for col in db.query(Collection).filter(Collection.summary_status == "running"):
            col.summary_status = "failed"
        db.commit()
