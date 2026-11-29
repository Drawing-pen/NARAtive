import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.services import billing, reminders

router = APIRouter(prefix="/internal", tags=["internal"])


@router.post("/daily")
def daily(x_cron_secret: str | None = Header(None), db: Session = Depends(get_db)):
    """Dipanggil sekali sehari oleh penjadwal eksternal (R38): pengingat langganan dan penyapu pembayaran."""
    if not settings.cron_secret:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tidak tersedia.")
    if not x_cron_secret or not secrets.compare_digest(x_cron_secret.encode(), settings.cron_secret.encode()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Rahasia tidak valid.")
    sent = reminders.send_due(db)
    expired = reminders.send_expired(db)
    checked, paid = billing.sweep(db)
    return {"reminders_sent": sent, "expired_notices_sent": expired, "payments_checked": checked, "payments_paid": paid}
