from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.db.models import AdminAction, User
from app.services import email_templates, mailer

MASK = "***"


def mask_email(email: str) -> str:
    local, at, domain = email.partition("@")
    if not at:
        return local[:1] + MASK
    shown = local[:1] + MASK + (local[-1] if len(local) > 2 else "")
    name, dot, suffix = domain.rpartition(".")
    host = (name[:1] + MASK + dot + suffix) if dot else (domain[:1] + MASK)
    return f"{shown}@{host}"


def mask_name(name: str) -> str:
    return " ".join(word[0] + MASK for word in name.split())


def find(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower(), User.deleted_at.is_(None)))


def _live(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None or user.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Akun tidak ditemukan.")
    return user


def _last_action(db: Session, user_id: int) -> dict | None:
    row = db.scalar(select(AdminAction).where(AdminAction.user_id == user_id).order_by(AdminAction.id.desc()).limit(1))
    return None if row is None else {"action": row.action, "reason": row.reason, "at": row.created_at}


def describe(db: Session, user: User) -> dict:
    return {
        "id": user.id, "masked_email": mask_email(user.email), "masked_name": mask_name(user.name), "tier": user.paid_tier,
        "role": user.role, "created_at": user.created_at, "status": "active" if user.is_active else "suspended",
        "last_action": _last_action(db, user.id),
    }


def lookup(db: Session, email: str) -> dict:
    user = find(db, email)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Akun tidak ditemukan.")
    return describe(db, user)


def suspend(db: Session, admin: User, user_id: int, reason: str) -> dict:
    user = _live(db, user_id)
    if user.role == "admin":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Akun admin tidak bisa ditangguhkan.")
    if not user.is_active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Akun ini sudah ditangguhkan.")
    user.is_active = False
    db.add(AdminAction(admin_id=admin.id, user_id=user.id, action="suspend", reason=reason, created_at=datetime.utcnow()))
    db.commit()
    mail = email_templates.account_suspended(user.name, reason)
    mailer.send(user.email, mail.subject, mail.text, mail.html)
    return {"id": user.id, "status": "suspended"}


def reactivate(db: Session, admin: User, user_id: int, reason: str) -> dict:
    user = _live(db, user_id)
    if user.is_active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Akun ini tidak sedang ditangguhkan.")
    user.is_active = True
    db.add(AdminAction(admin_id=admin.id, user_id=user.id, action="reactivate", reason=reason, created_at=datetime.utcnow()))
    db.commit()
    mail = email_templates.account_reactivated(user.name)
    mailer.send(user.email, mail.subject, mail.text, mail.html)
    return {"id": user.id, "status": "active"}


def audit(db: Session, limit: int) -> list[dict]:
    admin_user, target = aliased(User), aliased(User)
    rows = db.execute(
        select(AdminAction, admin_user.name, target.email)
        .outerjoin(admin_user, admin_user.id == AdminAction.admin_id)
        .outerjoin(target, target.id == AdminAction.user_id)
        .order_by(AdminAction.id.desc())
        .limit(limit)
    ).all()
    return [
        {"action": a.action, "reason": a.reason, "at": a.created_at, "admin_name": name or "", "masked_email": mask_email(email) if email else ""}
        for a, name, email in rows
    ]
