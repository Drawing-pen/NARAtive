import logging
import smtplib
import threading
from email.message import EmailMessage
from pathlib import Path

from app.core.config import settings
from app.services.email_templates import LOGO_CID

log = logging.getLogger("uvicorn.error")

LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "email-logo.png"

_sending: list[threading.Thread] = []


def _deliver(msg: EmailMessage) -> None:
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
            smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)
    except Exception:
        log.exception("Email gagal dikirim ke %s", msg["To"])


def _attach_logo(msg: EmailMessage) -> None:
    try:
        data = LOGO_PATH.read_bytes()
    except OSError:
        log.warning("Logo email tidak ditemukan: %s", LOGO_PATH)
        return
    msg.get_body(("html",)).add_related(data, "image", "png", cid=f"<{LOGO_CID}>", filename="narative.png", disposition="inline")


def send(to: str, subject: str, body: str, html: str | None = None, attachments: list[tuple[str, bytes, str]] | None = None) -> None:
    if not settings.smtp_host:
        log.info("[email belum diatur, tidak terkirim] ke %s | %s\n%s", to, subject, body)
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.smtp_from, to, subject
    msg.set_content(body)
    if html:
        msg.add_alternative(html, subtype="html")
        if f"cid:{LOGO_CID}" in html:
            _attach_logo(msg)
    for filename, data, media in attachments or []:
        maintype, _, subtype = media.partition("/")
        msg.add_attachment(data, maintype=maintype, subtype=subtype or "octet-stream", filename=filename)
    worker = threading.Thread(target=_deliver, args=(msg,), daemon=True)
    worker.start()
    alive = [t for t in _sending if _alive(t)]
    _sending[:] = alive + [worker] if hasattr(worker, "join") else alive


def _alive(worker) -> bool:
    return bool(getattr(worker, "is_alive", lambda: False)())


def wait_all(timeout: float = 60.0) -> int:
    waiting = list(_sending)
    for worker in waiting:
        join = getattr(worker, "join", None)
        if join is not None:
            join(timeout)
    _sending[:] = [t for t in _sending if _alive(t)]
    return len(waiting)
