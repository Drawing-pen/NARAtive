import logging
import threading
import time

from app.core.config import settings
from app.db.database import SessionLocal
from app.services import billing, reminders

log = logging.getLogger("uvicorn.error")

FIRST_DELAY_SECONDS = 60

_thread: threading.Thread | None = None
_stop = threading.Event()


def _job(name: str, work) -> int:
    try:
        with SessionLocal() as db:
            return work(db)
    except Exception:
        log.exception("Penjadwal: pekerjaan %s gagal", name)
        return 0


def run_once() -> dict:
    return {
        "reminders_sent": _job("pengingat", reminders.send_due),
        "expired_notices_sent": _job("pemberitahuan berakhir", reminders.send_expired),
        "payments_checked": _job("penyapu pembayaran", lambda db: billing.sweep(db)[0]),
    }


def _loop() -> None:
    if _stop.wait(FIRST_DELAY_SECONDS):
        return
    while True:
        run_once()
        if _stop.wait(max(1, settings.scheduler_interval_minutes) * 60):
            return


def start() -> bool:
    global _thread
    if not settings.scheduler_enabled or (_thread is not None and _thread.is_alive()):
        return False
    _stop.clear()
    _thread = threading.Thread(target=_loop, name="penjadwal-harian", daemon=True)
    _thread.start()
    return True


def stop() -> None:
    _stop.set()
