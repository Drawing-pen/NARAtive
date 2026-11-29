from datetime import datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import User
from app.services import email_templates, mailer

REMINDER_DAYS = 3
EXPIRED_NOTICE_DAYS = 7


def send_due(db: Session, now: datetime | None = None) -> int:
    """Kirim pengingat langganan hampir habis, sekali per masa berlaku (R38). Mengembalikan jumlah email yang dikirim."""
    now = now or datetime.utcnow()
    users = db.scalars(
        select(User).where(
            User.is_active.is_(True), User.deleted_at.is_(None), User.tier != "free",
            User.tier_expires_at.is_not(None), User.tier_expires_at > now, User.tier_expires_at <= now + timedelta(days=REMINDER_DAYS),
            or_(User.expiry_reminded_for.is_(None), User.expiry_reminded_for != User.tier_expires_at),
        )
    ).all()
    for user in users:
        days_left = int((user.tier_expires_at - now).total_seconds() // 86400)
        mail = email_templates.subscription_reminder(user, days_left)
        mailer.send(user.email, mail.subject, mail.text, mail.html)
        user.expiry_reminded_for = user.tier_expires_at
    db.commit()
    return len(users)


def send_expired(db: Session, now: datetime | None = None) -> int:
    now = now or datetime.utcnow()
    users = db.scalars(
        select(User).where(
            User.is_active.is_(True), User.deleted_at.is_(None), User.tier != "free",
            User.tier_expires_at.is_not(None), User.tier_expires_at <= now, User.tier_expires_at > now - timedelta(days=EXPIRED_NOTICE_DAYS),
            or_(User.expiry_notified_for.is_(None), User.expiry_notified_for != User.tier_expires_at),
        )
    ).all()
    for user in users:
        mail = email_templates.subscription_expired(user)
        mailer.send(user.email, mail.subject, mail.text, mail.html)
        user.expiry_notified_for = user.tier_expires_at
    db.commit()
    return len(users)
