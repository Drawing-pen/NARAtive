from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import (
    AccountLookupIn, AccountOut, AccountStatusOut, AdminOverviewOut, AdminPaymentList, AuditEntryOut, PaymentCheckOut, ReactivateIn, SuspendIn,
)
from app.core.security import require_admin
from app.db.database import get_db
from app.db.models import Transaction, User
from app.services import account_admin, admin_stats, billing

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview", response_model=AdminOverviewOut)
def overview(
    year: int | None = Query(None, ge=2000, le=2100),
    month: int | None = Query(None, ge=1, le=12),
    include_admin: bool = Query(False),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if month is not None and year is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Pilih tahun untuk bulan yang dipilih.")
    return admin_stats.overview(db, year, month, include_admin)


def _transaction(db: Session, order_id: str) -> Transaction:
    tx = db.scalar(select(Transaction).where(Transaction.order_id == order_id))
    if tx is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaksi tidak ditemukan.")
    return tx


PAYMENT_STATUSES = "^(pending|paid|failed|expired|cancelled)$"


@router.get("/payments", response_model=AdminPaymentList)
def list_payments(
    status_filter: str | None = Query(None, alias="status", pattern=PAYMENT_STATUSES),
    year: int | None = Query(None, ge=2000, le=2100),
    month: int | None = Query(None, ge=1, le=12),
    limit: int = Query(50, ge=1, le=100),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if month is not None and year is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Pilih tahun untuk bulan yang dipilih.")
    return admin_stats.payments_list(db, status_filter, year, month, limit)


@router.get("/payments/{order_id}", response_model=PaymentCheckOut)
def inspect_payment(order_id: str, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    return billing.inspect(db, _transaction(db, order_id))


@router.post("/payments/{order_id}/sync", response_model=PaymentCheckOut)
def sync_payment(order_id: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return billing.sync(db, _transaction(db, order_id), actor_id=admin.id)


@router.post("/accounts/lookup", response_model=AccountOut)
def lookup_account(body: AccountLookupIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    return account_admin.lookup(db, body.email)


@router.post("/accounts/{user_id}/suspend", response_model=AccountStatusOut)
def suspend_account(user_id: int, body: SuspendIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return account_admin.suspend(db, admin, user_id, body.reason)


@router.post("/accounts/{user_id}/reactivate", response_model=AccountStatusOut)
def reactivate_account(user_id: int, body: ReactivateIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return account_admin.reactivate(db, admin, user_id, body.reason)


@router.get("/audit", response_model=list[AuditEntryOut])
def audit_log(limit: int = Query(20, ge=1, le=100), _: User = Depends(require_admin), db: Session = Depends(get_db)):
    return account_admin.audit(db, limit)
