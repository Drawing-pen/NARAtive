import logging
import queue
import threading
from datetime import datetime

from sqlalchemy import select

from app.db.database import SessionLocal
from app.ml.analyzer import summarize
from app.core.config import settings
from app.core.security import has_tier
from app.db.models import Document, User
from app.services import heaviness
from app.services import character_ai, characters, llm_analyzer, summarizer
from app.services.llm_analyzer import AnalysisError
from app.services.summarizer import SummaryError, configured

log = logging.getLogger("uvicorn.error")

_queue: "queue.Queue[int]" = queue.Queue()
_workers: list[threading.Thread] = []


def enqueue(doc_id: int) -> None:
    _queue.put(doc_id)


def process(doc_id: int) -> None:
    db = SessionLocal()
    try:
        doc = db.get(Document, doc_id)
        if doc is None:
            return
        doc.status, doc.analysis_progress = "analyzing", 0
        db.commit()
        paras = list(doc.paragraphs)

        def on_progress(done: int, total: int) -> None:
            doc.analysis_progress = 90 * done // total
            db.commit()

        results = llm_analyzer.analyze([(p.chapter_no, p.text) for p in paras], on_progress=on_progress)
        for p, r in zip(paras, results):
            p.profanity, p.sexual, p.violence = r["profanity"], r["sexual"], r["violence"]
            p.emotion = p.emotion_score = None
        if configured():
            doc.analysis_progress = 95
            db.commit()
            try:
                doc.heaviness_ai, doc.heaviness_note = heaviness.rate_document(doc)
            except SummaryError as e:
                log.warning("Penilaian bobot cerita oleh Gemini dilewati untuk dokumen %s: %s", doc_id, e)
        s = summarize(results, ai=doc.heaviness_ai)
        doc.pct_profanity, doc.pct_sexual, doc.pct_violence = s["pct"]["profanity"], s["pct"]["sexual"], s["pct"]["violence"]
        doc.rating, doc.dominant_emotion = s["rating"], None
        doc.pct_adult, doc.heaviness = s["adult"], s["heaviness"]
        doc.status, doc.analyzed_at, doc.analysis_progress = "done", datetime.utcnow(), 100
        db.commit()
        owner = db.get(User, doc.user_id)
        if owner is not None and has_tier(owner, "middle") and configured():
            _start_summary(db, doc_id)
        if owner is not None and has_tier(owner, "middle") and character_ai.available():
            characters.run(doc_id)
    except Exception as e:
        log.exception("Analisis dokumen %s gagal", doc_id)
        db.rollback()
        doc = db.get(Document, doc_id)
        if doc is not None:
            doc.status = "failed"
            if isinstance(e, AnalysisError):
                doc.failure_reason = str(e)
            db.commit()
    finally:
        db.close()


def _start_summary(db, doc_id: int) -> None:
    try:
        doc = db.get(Document, doc_id)
        if doc is None or doc.summary_status == "running":
            return
        doc.summary_status, doc.summary = "running", None
        db.commit()
        summarizer.start(doc_id)
    except Exception:
        log.exception("Rangkuman otomatis dokumen %s tidak bisa dimulai", doc_id)
        db.rollback()


def _loop(source: "queue.Queue[int]") -> None:
    while True:
        doc_id = source.get()
        try:
            process(doc_id)
        except Exception:
            log.exception("Worker analisis: dokumen %s dilewati", doc_id)
        finally:
            source.task_done()


def start_worker() -> None:
    if _workers:
        return
    with SessionLocal() as db:
        pending = db.scalars(
            select(Document.id).where(Document.status.in_(("queued", "analyzing"))).order_by(Document.id)
        ).all()
    for doc_id in pending:
        enqueue(doc_id)
    if pending:
        log.info("%d dokumen belum selesai dimasukkan kembali ke antrean.", len(pending))
    for number in range(1, max(1, settings.analysis_workers) + 1):
        worker = threading.Thread(target=_loop, args=(_queue,), name=f"analysis-worker-{number}", daemon=True)
        _workers.append(worker)
        worker.start()