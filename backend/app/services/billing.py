import logging
import time
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.plans import LIMITS, PAY_PER_CHECK_PRICE, PERIOD_DAYS, PLAN_LABEL, UPGRADE_PRICE
from app.db.models import Document, PaymentEvent, Transaction, UsageQuota, User
from app.services import email_templates, mailer, payments
from app.services import invoice as invoice_service

log = logging.getLogger("uvicorn.error")

RECHECK_DAYS = 7
FINAL_STATUSES = ("expired", "cancelled", "failed")
TIER_RANK = {"free": 0, "middle": 1, "high": 2}
MONTHS_ID = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]


def _limit_reached(message: str) -> HTTPException:
    return HTTPException(status.HTTP_402_PAYMENT_REQUIRED, message)    # 402: UI menawarkan tautan ke halaman paket


# --- kuota dan batas tingkatan -------------------------------------------------

def current_period(now: datetime | None = None) -> str:
    return (now or datetime.utcnow()).strftime("%Y-%m")


def next_reset(now: datetime | None = None) -> datetime:
    now = now or datetime.utcnow()
    return datetime(now.year + (now.month == 12), now.month % 12 + 1, 1)


def used_this_month(db: Session, user: User) -> int:
    row = db.scalar(select(UsageQuota).where(UsageQuota.user_id == user.id, UsageQuota.period == current_period()))
    return row.used if row else 0


def active_books(db: Session, user: User) -> int:
    return db.scalar(select(func.count()).select_from(Document).where(Document.user_id == user.id, Document.status.notin_(("failed", "not_novel")))) or 0


def books_being_read(db: Session, user: User) -> int:
    return db.scalar(select(func.count()).select_from(Document).where(Document.user_id == user.id, Document.status == "reading")) or 0


def remaining_analyses(db: Session, user: User) -> int | None:
    monthly = LIMITS[user.access_tier].monthly
    if monthly is None:
        return None
    return max(0, monthly - used_this_month(db, user)) + user.extra_checks


def ensure_can_upload(db: Session, user: User, page_count: int) -> None:
    """Periksa batas halaman, kapasitas koleksi, dan kuota bulanan (UC-01 langkah 3)."""
    limits = LIMITS[user.access_tier]
    label = PLAN_LABEL[user.access_tier]
    if limits.max_pages is not None and page_count > limits.max_pages:
        raise _limit_reached(
            f"Batas halaman tercapai: file ini {page_count} halaman, paket {label} maksimal {limits.max_pages} halaman per unggahan. "
            "Naikkan paketmu untuk mengunggah file yang lebih panjang."
        )
    if limits.max_active is not None and active_books(db, user) >= limits.max_active:
        raise _limit_reached(
            f"Koleksi aktif penuh: paket {label} maksimal {limits.max_active} e-book. Hapus e-book yang tidak dipakai atau naikkan paketmu."
        )
    if limits.monthly is not None and remaining_analyses(db, user) <= books_being_read(db, user):
        reset = next_reset()
        raise _limit_reached(
            f"Kuota analisis bulan ini habis ({limits.monthly} per bulan). Beli analisis tambahan, "
            f"atau tunggu kuota direset pada 1 {MONTHS_ID[reset.month - 1]} {reset.year}."
        )


def consume_analysis(db: Session, user: User) -> str:
    """Catat satu analisis (UC-01 pasca-kondisi). Kuota bulanan dipakai dulu, lalu analisis tambahan hasil pay-per-check."""
    period = current_period()
    row = db.scalar(select(UsageQuota).where(UsageQuota.user_id == user.id, UsageQuota.period == period))
    if row is None:
        row = UsageQuota(user_id=user.id, period=period, used=0)
        db.add(row)
    monthly = LIMITS[user.access_tier].monthly
    if monthly is not None and row.used >= monthly:
        user.extra_checks = max(0, user.extra_checks - 1)
        return "extra"
    row.used += 1
    return "monthly"


def refund_analysis(db: Session, user: User, source: str | None) -> bool:
    if source == "extra":
        user.extra_checks += 1
        return True
    if source == "monthly":
        row = db.scalar(select(UsageQuota).where(UsageQuota.user_id == user.id, UsageQuota.period == current_period()))
        if row is not None and row.used > 0:
            row.used -= 1
            return True
    return False


# --- transaksi -----------------------------------------------------------------

def price_for(kind: str, plan: str | None, quantity: int) -> int:
    return UPGRADE_PRICE[plan] if kind == "upgrade" else PAY_PER_CHECK_PRICE * quantity


def _gateway_amount(data: dict) -> int | None:
    if data.get("gross_amount") is None:
        return None
    try:
        return int(float(data["gross_amount"]))
    except (TypeError, ValueError):
        return None


def record(db: Session, tx: Transaction, source: str, note: str = "", *, gateway: dict | None = None,
           actor_id: int | None = None, skip_repeat: bool = False) -> None:
    """Catat satu kejadian pembayaran sebagai bukti (R35). Pemanggil yang menyimpan (commit)."""
    data = gateway or {}
    raw = str(data.get("transaction_status") or "") or None
    amount = _gateway_amount(data) if data else None
    kind = str(data.get("payment_type") or "") or None
    note = note[:255]
    if skip_repeat:
        last = db.scalar(select(PaymentEvent).where(PaymentEvent.transaction_id == tx.id).order_by(PaymentEvent.id.desc()).limit(1))
        if last is not None and (last.source, last.note, last.gateway_status, last.gateway_amount) == (source, note, raw, amount):
            return
    db.add(PaymentEvent(
        transaction_id=tx.id, source=source, gateway_status=raw, gateway_amount=amount, payment_type=kind, note=note, actor_id=actor_id,
    ))


def _events(db: Session, tx: Transaction) -> list[dict]:
    rows = db.scalars(select(PaymentEvent).where(PaymentEvent.transaction_id == tx.id).order_by(PaymentEvent.created_at, PaymentEvent.id)).all()
    return [
        {
            "at": e.created_at, "source": e.source, "gateway_status": e.gateway_status, "amount": e.gateway_amount,
            "method": payments.method_label({"payment_type": e.payment_type}) if e.payment_type else None,
            "note": e.note, "by_admin": e.actor_id is not None,
        }
        for e in rows
    ]


def _reconcile(db: Session, tx: Transaction, only_paid: bool = False, source: str = "reconcile") -> None:
    try:
        data = payments.fetch_status(tx.order_id)
    except payments.PaymentError:
        return
    new_status = payments.map_status(str(data.get("transaction_status", "")))
    if new_status == "paid":
        amount = _gateway_amount(data)
        if amount != tx.amount:
            log.warning("Penelusuran %s ditolak: nominal Midtrans %s berbeda dari pesanan %s", tx.order_id, amount, tx.amount)
            record(db, tx, source, f"Ditolak: nominal Midtrans {amount} berbeda dari pesanan {tx.amount}", gateway=data, skip_repeat=True)
            db.commit()
            return
        settle(db, tx, data, source=source)
    elif new_status and not only_paid:
        if tx.status != new_status:
            record(db, tx, source, f"Status berubah menjadi {new_status}", gateway=data)
        tx.status = new_status
        db.commit()


def _midtrans_live(tx: Transaction) -> bool:
    return tx.provider == "midtrans" and payments.provider() == "midtrans"


def refresh(db: Session, tx: Transaction) -> Transaction:
    """Transaksi Midtrans yang menunggu ditanyakan ke Midtrans (notifikasi bisa terlewat); status akhir yang baru juga dicek ulang
    untuk pembayaran yang terlambat (R32); VA yang lewat batas waktunya dianggap kedaluwarsa."""
    if _midtrans_live(tx):
        if tx.status == "pending":
            _reconcile(db, tx)
        elif tx.status in FINAL_STATUSES and tx.created_at >= datetime.utcnow() - timedelta(days=RECHECK_DAYS):
            _reconcile(db, tx, only_paid=True)
    if tx.status == "pending" and tx.expires_at <= datetime.utcnow():
        tx.status = "expired"
        record(db, tx, "expire", "Melewati batas waktu pembayaran")
        db.commit()
    return tx


def recheck(db: Session, tx: Transaction) -> Transaction:
    """Pemeriksaan atas permintaan pengguna (R32): tanpa batas umur pesanan."""
    if tx.status != "paid" and _midtrans_live(tx):
        _reconcile(db, tx, only_paid=tx.status != "pending", source="user_check")
    if tx.status == "pending" and tx.expires_at <= datetime.utcnow():
        tx.status = "expired"
        record(db, tx, "expire", "Melewati batas waktu pembayaran")
        db.commit()
    return tx


def _described(db: Session, tx: Transaction, gateway: dict, message: str, can_sync: bool, applied: bool) -> dict:
    buyer = db.get(User, tx.user_id)
    return {
        "buyer_name": buyer.name if buyer else "", "buyer_email": buyer.email if buyer else "",
        "buyer_deleted_at": buyer.deleted_at if buyer else None, "events": _events(db, tx),
        "order_id": tx.order_id, "provider": tx.provider, "kind": tx.kind, "plan": tx.plan, "quantity": tx.quantity,
        "local_status": tx.status, "local_amount": tx.amount, "local_method": tx.payment_method,
        "created_at": tx.created_at, "expires_at": tx.expires_at, "paid_at": tx.paid_at,
        "gateway": gateway, "can_sync": can_sync, "applied": applied, "message": message,
    }


def _inspect(db: Session, tx: Transaction) -> tuple[dict, dict | None]:
    gateway = {"checked": False, "status": None, "raw_status": None, "amount": None, "method": None}
    data = None
    if tx.provider != "midtrans":
        return _described(db, tx, gateway, "Pesanan ini berasal dari mode simulasi; tidak ada data di Midtrans.", False, False), None
    if payments.provider() != "midtrans":
        return _described(db, tx, gateway, "Kunci Midtrans belum diatur di server; pesanan tidak bisa diperiksa.", False, False), None
    try:
        data = payments.fetch_status(tx.order_id)
    except payments.PaymentError:
        return _described(db, tx, gateway, "Midtrans tidak merespons. Coba lagi sebentar lagi.", False, False), None
    raw = str(data.get("transaction_status") or "") or None
    gateway = {
        "checked": True, "status": payments.map_status(raw or ""), "raw_status": raw,
        "amount": _gateway_amount(data), "method": payments.method_label(data),
    }
    if gateway["status"] == "paid":
        if tx.status == "paid":
            return _described(db, tx, gateway, "Sudah tercatat berhasil dan sesuai dengan Midtrans.", False, False), data
        if gateway["amount"] == tx.amount:
            message = "Midtrans mencatat pembayaran ini lunas, tetapi di NARAtive belum berhasil. Tekan Sinkronkan untuk mencatatnya."
            return _described(db, tx, gateway, message, True, False), data
        message = "Midtrans mencatat lunas tetapi nominalnya berbeda dari pesanan. Periksa manual di dashboard Midtrans."
        return _described(db, tx, gateway, message, False, False), data
    if tx.status == "paid":
        message = "Tercatat berhasil di NARAtive tetapi Midtrans tidak melaporkan lunas. Periksa di dashboard Midtrans."
        return _described(db, tx, gateway, message, False, False), data
    return _described(db, tx, gateway, "Midtrans belum mencatat pembayaran lunas untuk pesanan ini.", False, False), data


def inspect(db: Session, tx: Transaction) -> dict:
    return _inspect(db, tx)[0]


def sync(db: Session, tx: Transaction, actor_id: int | None = None) -> dict:
    result, data = _inspect(db, tx)
    if not result["can_sync"]:
        record(db, tx, "admin_sync", f"Sinkronisasi dicoba tetapi tidak diterapkan: {result['message']}", actor_id=actor_id)
        db.commit()
        result["events"] = _events(db, tx)
        return result
    settle(db, tx, data, source="admin_sync", actor_id=actor_id)
    message = "Pembayaran dicatat berhasil; paket atau analisis pengguna sudah diterapkan dan invoice dikirim."
    return _described(db, tx, result["gateway"], message, False, True)


def settle(db: Session, tx: Transaction, gateway: dict | None = None, source: str = "settle", actor_id: int | None = None) -> None:
    """Pembayaran terkonfirmasi: terapkan hasil pembelian lalu kirim invoice. Aman dipanggil berulang (notifikasi ganda)."""
    if tx.status == "paid":
        return
    user = db.get(User, tx.user_id)
    now = datetime.utcnow()
    tx.status, tx.paid_at = "paid", now
    if gateway:
        tx.payment_method = payments.method_label(gateway) or tx.payment_method
    record(db, tx, source, "Pembayaran dicatat berhasil", gateway=gateway, actor_id=actor_id)
    if tx.kind == "upgrade":
        active = user.paid_tier != "free" and user.tier_expires_at and user.tier_expires_at > now
        start = user.tier_expires_at if active else now
        user.tier, user.tier_expires_at = tx.plan, start + timedelta(days=PERIOD_DAYS)
    else:
        user.extra_checks += tx.quantity
    db.commit()
    send_invoice(user, tx)


INVOICE_COOLDOWN_SECONDS = 60
_invoice_sent: dict[str, float] = {}


def send_invoice(user: User, tx: Transaction) -> None:
    mail = email_templates.invoice(user, tx)
    try:
        attachments = [(f"Invoice NARAtive {tx.order_id}.pdf", invoice_service.pdf(user, tx), "application/pdf")]
    except Exception:
        log.exception("Lampiran PDF invoice %s gagal dibuat", tx.order_id)
        attachments = []
    mailer.send(user.email, mail.subject, mail.text, mail.html, attachments=attachments)


def resend_invoice(user: User, tx: Transaction) -> None:
    now = time.monotonic()
    last = _invoice_sent.get(tx.order_id)
    if last is not None and now - last < INVOICE_COOLDOWN_SECONDS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Invoice baru saja dikirim. Coba lagi sebentar lagi.")
    _invoice_sent[tx.order_id] = now
    send_invoice(user, tx)


SWEEP_LIMIT = 100


def sweep(db: Session) -> tuple[int, int]:
    """Penyapu harian (R38): tanya Midtrans untuk pesanan yang menunggu atau berstatus akhir baru-baru ini; kembalikan (diperiksa, baru lunas)."""
    if payments.provider() != "midtrans":
        return 0, 0
    since = datetime.utcnow() - timedelta(days=RECHECK_DAYS)
    rows = db.scalars(
        select(Transaction)
        .where(
            Transaction.provider == "midtrans",
            or_(Transaction.status == "pending", and_(Transaction.status.in_(FINAL_STATUSES), Transaction.created_at >= since)),
        )
        .order_by(Transaction.created_at.desc(), Transaction.id.desc())
        .limit(SWEEP_LIMIT)
    ).all()
    paid = 0
    for tx in rows:
        refresh(db, tx)
        paid += tx.status == "paid"
    return len(rows), paid
