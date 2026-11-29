import secrets
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.models import Collection, EmailVerification, PasswordReset, SensitivityProfile, Transaction, UsageQuota, User
from app.services import deletions, images

DELETED_NAME = "Akun terhapus"


def anonymous_email(user_id: int) -> str:
    return f"akun-terhapus-{user_id}@terhapus.invalid"


def delete_account(db: Session, user: User) -> None:
    """Soft delete (R36): isi bacaan dihapus permanen, tetapi baris akun dianonimkan dan transaksinya dipertahankan sebagai bukti."""
    pictures = []
    documents = list(user.documents)
    for doc in documents:
        pictures.append(doc.cover_path)
        pictures.extend(c.photo_path for c in doc.characters)
        db.delete(doc)
    db.flush()
    for model in (UsageQuota, Collection, SensitivityProfile):
        db.execute(delete(model).where(model.user_id == user.id))
    db.execute(delete(EmailVerification).where(EmailVerification.email == user.email))
    db.execute(delete(PasswordReset).where(PasswordReset.email == user.email))
    transactions = db.scalar(select(func.count()).select_from(Transaction).where(Transaction.user_id == user.id)) or 0
    deletions.log(db, "account", user.id, user.id, f"paket={user.paid_tier}; ebook={len(documents)}; transaksi={transactions}")
    user.name = DELETED_NAME
    user.email = anonymous_email(user.id)
    user.password_hash = hash_password(secrets.token_urlsafe(32))
    user.is_active = False
    user.deleted_at = datetime.utcnow()
    user.tier, user.tier_expires_at, user.extra_checks = "free", None, 0
    db.commit()
    images.remove(*pictures)
