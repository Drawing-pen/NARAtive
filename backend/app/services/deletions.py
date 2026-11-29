from sqlalchemy.orm import Session

from app.db.models import DeletionLog


def log(db: Session, kind: str, user_id: int, item_id: int, detail: str) -> None:
    """Catat satu penghapusan (R36). Pemanggil yang menyimpan (commit)."""
    db.add(DeletionLog(kind=kind, user_id=user_id, item_id=item_id, detail=detail[:255]))
