import logging
import math
import os
import uuid

import pymupdf

from fastapi.responses import Response
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.services.export import build_pdf
from app.services.jobs import enqueue
from app.services.llm_analyzer import available as analysis_ready
from app.db.models import Chapter, Character, CharacterRelation, Document, Paragraph, User
from app.extraction import ocr
from app.extraction.epub_utils import EpubError
from app.extraction.reader import read_document
from app.services import billing, deletions, doc_type, images, language, rating as rating_service, reader_jobs
from app.services import characters as character_service
from app.services import collections as collection_service
from app.services import summarizer
from app.api.schemas import ChapterOut, CharactersOut, DocumentOut, DocumentRename, ParagraphOut, RatingOut, RelationOut, SummaryOut, UploadCheckOut
from app.core.security import ensure_tier, get_current_user, require_tier

router = APIRouter(prefix="/documents", tags=["documents"])
log = logging.getLogger("uvicorn.error")


def _own_document(db: Session, user: User, doc_id: int) -> Document:
    doc = db.get(Document, doc_id)
    if not doc or doc.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dokumen tidak ditemukan.")
    return doc


def _start_pdf(db: Session, user: User, filename: str, data: bytes) -> Document:
    try:
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass or pdf.page_count == 0:
                raise ValueError("PDF terkunci atau kosong")
            page_count = pdf.page_count
            special = ocr.count_pages_needing_ocr(pdf) if settings.ocr_enabled and settings.ocr_max_pages > 0 else 0
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, reader_jobs.UNREADABLE)
    if settings.ocr_enabled and 0 < settings.ocr_max_pages < special:
        raise _ocr_over_limit(special)
    billing.ensure_can_upload(db, user, page_count)
    doc = Document(
        user_id=user.id,
        title=os.path.splitext(filename)[0][:255],
        filename=os.path.basename(filename)[:255],
        page_count=page_count,
        paragraph_count=0,
        read_pages=0,
        status="reading",
    )
    db.add(doc)
    db.commit()
    try:
        reader_jobs.store(doc.id, data)
    except OSError:
        log.exception("Berkas unggahan tidak bisa disimpan sementara")
        db.delete(doc)
        db.commit()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File tidak dapat dibaca atau gagal disimpan. Coba unggah lagi.")
    reader_jobs.enqueue_read(doc.id)
    return doc


def _accepted_upload(file: UploadFile) -> tuple[str, bytes]:
    ext = os.path.splitext((file.filename or "").lower())[1]
    allowed = {
        ".pdf": ("application/pdf", "application/octet-stream"),
        ".epub": ("application/epub+zip", "application/octet-stream", "application/zip"),
    }
    if ext not in allowed or file.content_type not in allowed[ext]:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Format file tidak didukung. Unggah file berformat PDF atau EPUB.")
    data = file.file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Berkas terlalu besar: maksimal {settings.max_upload_mb} MB.")
    return ext, data


def _ocr_over_limit(special: int) -> HTTPException:
    return HTTPException(
        status.HTTP_400_BAD_REQUEST,
        f"Berkas ini punya {special} halaman yang harus dibaca khusus, melebihi batas {settings.ocr_max_pages} halaman per berkas. "
        "Pecah menjadi beberapa berkas yang lebih pendek lalu kelompokkan sebagai seri.",
    )


@router.post("/check", response_model=UploadCheckOut)
def check_upload(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    ext, data = _accepted_upload(file)
    if ext != ".pdf":
        return UploadCheckOut(kind="epub", page_count=0, ocr_pages=0, estimated_minutes=0, level="ok", message="")
    try:
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass or pdf.page_count == 0:
                raise ValueError("PDF terkunci atau kosong")
            page_count = pdf.page_count
            special = ocr.count_pages_needing_ocr(pdf) if settings.ocr_enabled else 0
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, reader_jobs.UNREADABLE)
    if settings.ocr_enabled and 0 < settings.ocr_max_pages < special:
        raise _ocr_over_limit(special)
    minutes = max(1, math.ceil(special * settings.ocr_seconds_per_page / 60)) if special else 0
    if special >= settings.ocr_split_pages:
        level = "split"
        message = (
            f"Naskah ini punya {special} halaman yang harus dibaca khusus oleh sistem, sekitar {minutes} menit, dan hasil bacaannya bisa kurang akurat. "
            f"Disarankan memecahnya menjadi beberapa berkas di bawah {settings.ocr_split_pages} halaman lalu mengelompokkannya sebagai seri "
            "(fitur Buku Utuh di paket High menyatukan hasilnya)."
        )
    elif special >= settings.ocr_confirm_pages:
        level = "confirm"
        message = (
            f"Naskah ini punya {special} halaman yang harus dibaca khusus oleh sistem, sekitar {minutes} menit. "
            "Pembacaan berjalan di server dan membuat analisis lebih lama. Lanjutkan?"
        )
    else:
        level, message = "ok", ""
    return UploadCheckOut(kind="pdf", page_count=page_count, ocr_pages=special, estimated_minutes=minutes, level=level, message=message)


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not analysis_ready():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Layanan AI belum dikonfigurasi di server. Hubungi pengelola sistem.")

    ext, data = _accepted_upload(file)
    if ext == ".pdf":
        return _start_pdf(db, user, file.filename, data)

    os.makedirs(settings.upload_dir, exist_ok=True)
    stored = os.path.join(settings.upload_dir, f"{uuid.uuid4().hex}{ext}")
    try:
        with open(stored, "wb") as f:
            f.write(data)
        parsed = read_document(stored, ext)
        page_count, chapter_titles, paragraphs = parsed.page_count, parsed.titles, parsed.blocks
        if not paragraphs:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "File tidak berisi teks yang dapat dianalisis.")
        billing.ensure_can_upload(db, user, page_count)
        novel = doc_type.classify([b.text for _, b in paragraphs], timeout=settings.document_type_timeout) == "novel"

        doc = Document(
            user_id=user.id,
            title=os.path.splitext(file.filename)[0][:255],
            filename=os.path.basename(file.filename)[:255],
            page_count=page_count,
            paragraph_count=len(paragraphs) if novel else 0,
            status="queued" if novel else "not_novel",
        )
        if novel:
            doc.language = language.detect([b.text for _, b in paragraphs])
            doc.chapters = [Chapter(number=i + 1, title=t[:255]) for i, t in enumerate(chapter_titles)]
            doc.paragraphs = [
                Paragraph(idx=i, chapter_no=n, text=b.text, markdown=b.markdown, kind=b.kind) for i, (n, b) in enumerate(paragraphs)
            ]
        db.add(doc)
        if novel:
            doc.quota_source = billing.consume_analysis(db, user)
        db.commit()
    except HTTPException:
        raise
    except EpubError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    except Exception:
        log.exception("Unggahan gagal diproses")  #
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File tidak dapat dibaca atau gagal disimpan. Coba unggah lagi.")
    finally:
        try:
            os.remove(stored)
        except FileNotFoundError:
            pass
        except OSError:
            log.warning("File sementara %s tidak bisa dihapus.", stored)

    if doc.status == "queued":
        enqueue(doc.id)
    return doc


@router.get("", response_model=list[DocumentOut])
def list_documents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc())
    ).all()


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = _own_document(db, user, doc_id)
    pictures = [doc.cover_path, *(c.photo_path for c in doc.characters)]
    deletions.log(db, "document", user.id, doc.id, f"halaman={doc.page_count}; status={doc.status}; rating={doc.rating or '-'}")
    if doc.status in ("queued", "analyzing") and doc.quota_source:
        billing.refund_analysis(db, user, doc.quota_source)
    db.delete(doc)
    db.flush()
    collection_service.prune_empty(db, user.id)
    db.commit()
    images.remove(*pictures)
    reader_jobs.discard(doc_id)


@router.patch("/{doc_id}", response_model=DocumentOut)
def rename_document(doc_id: int, body: DocumentRename, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = _own_document(db, user, doc_id)
    doc.title = body.title
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/{doc_id}/export")
def export_document(doc_id: int, user: User = Depends(require_tier("high")), db: Session = Depends(get_db)):
    from app.ml.analyzer import THRESHOLDS

    doc = _own_document(db, user, doc_id)
    if doc.status != "done":
        raise HTTPException(status.HTTP_409_CONFLICT, "Analisis belum selesai.")
    try:
        pdf = build_pdf(doc, doc.chapters, doc.paragraphs, THRESHOLDS)
    except Exception:
        log.exception("Gagal menyusun PDF hasil analisis dokumen %s", doc_id)
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Gagal menyusun PDF. Coba lagi.")
    safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in doc.title).strip()[:80] or "hasil"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="NARAtive - {safe}.pdf"'})


@router.get("/{doc_id}/rating", response_model=RatingOut)
def rating_breakdown(doc_id: int, user: User = Depends(require_tier("middle")), db: Session = Depends(get_db)):
    doc = _own_document(db, user, doc_id)
    if doc.status != "done":
        raise HTTPException(status.HTTP_409_CONFLICT, "Analisis belum selesai.")
    return rating_service.breakdown(db, doc)


@router.get("/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _own_document(db, user, doc_id)


@router.get("/{doc_id}/chapters", response_model=list[ChapterOut])
def get_chapters(doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _own_document(db, user, doc_id).chapters


@router.get("/{doc_id}/paragraphs", response_model=list[ParagraphOut])
def get_paragraphs(doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _own_document(db, user, doc_id).paragraphs


def _summary_out(doc: Document) -> SummaryOut:
    done = sum(1 for c in doc.chapters if c.summary)
    total = len(doc.chapters)
    progress = min(100, round(done / total * 100)) if total else 0
    return SummaryOut(
        status=doc.summary_status,
        progress=progress if doc.summary_status == "running" else None,
        done_chapters=done,
        total_chapters=total,
        overall=doc.summary,
        chapters=doc.chapters,
    )


@router.get("/{doc_id}/summary", response_model=SummaryOut)
def get_summary(doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = _own_document(db, user, doc_id)
    if doc.summary_status is None:
        ensure_tier(user, "middle")
    return _summary_out(doc)


@router.post("/{doc_id}/summary", response_model=SummaryOut, status_code=status.HTTP_202_ACCEPTED)
def create_summary(doc_id: int, user: User = Depends(require_tier("middle")), db: Session = Depends(get_db)):
    doc = _own_document(db, user, doc_id)
    if doc.status != "done":
        raise HTTPException(status.HTTP_409_CONFLICT, "Rangkuman bisa dibuat setelah analisis selesai.")
    if not summarizer.configured():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Layanan rangkuman belum diatur di server (GEMINI_API_KEY kosong).")
    if doc.summary_status != "running":
        resume = doc.summary_status in ("failed", "partial")
        doc.summary_status, doc.summary = "running", None
        if not resume:
            for c in doc.chapters:
                c.summary, c.summary_source = None, None
        db.commit()
        summarizer.start(doc.id)
    return _summary_out(doc)


def _characters_out(db: Session, doc: Document) -> CharactersOut:
    chars = db.scalars(
        select(Character).where(Character.document_id == doc.id).order_by(Character.mention_count.desc(), Character.id)
    ).all()
    rows = db.execute(
        select(CharacterRelation, Chapter.number)
        .join(Chapter, Chapter.id == CharacterRelation.chapter_id)
        .where(Chapter.document_id == doc.id)
        .order_by(Chapter.number, CharacterRelation.id)
    ).all()
    relations = [
        RelationOut(chapter=number, a=r.character_a_id, b=r.character_b_id, type=r.relation_type, weight=r.weight)
        for r, number in rows
    ]
    progress = min(100, max(0, doc.characters_progress or 0)) if doc.characters_status == "running" else None
    return CharactersOut(status=doc.characters_status, progress=progress, characters=chars, relations=relations)


@router.get("/{doc_id}/characters", response_model=CharactersOut)
def get_characters(doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = _own_document(db, user, doc_id)
    if doc.characters_status is None:
        ensure_tier(user, "middle")
    return _characters_out(db, doc)


@router.post("/{doc_id}/characters", response_model=CharactersOut, status_code=status.HTTP_202_ACCEPTED)
def detect_characters(doc_id: int, user: User = Depends(require_tier("middle")), db: Session = Depends(get_db)):
    doc = _own_document(db, user, doc_id)
    if doc.status != "done":
        raise HTTPException(status.HTTP_409_CONFLICT, "Tokoh bisa dideteksi setelah analisis selesai.")
    if not character_service.character_ai.available():
        raise HTTPException(status.HTTP_409_CONFLICT, "Deteksi tokoh butuh layanan AI (9router atau Gemini) di server.")
    if doc.characters_status != "running":
        doc.characters_status, doc.characters_progress = "running", 0
        db.commit()
        character_service.start(doc.id)
    return _characters_out(db, doc)