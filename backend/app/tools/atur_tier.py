import sys
from datetime import datetime, timedelta

from sqlalchemy import select

from app.core.security import TIER_RANK
from app.db.database import SessionLocal
from app.db.models import User


def _usage() -> None:
    print(f"Pemakaian: python -m app.tools.atur_tier email@kamu.com {'|'.join(TIER_RANK)} [hari]")
    print("hari = masa berlaku dari sekarang (boleh pecahan, mis. 2.5; negatif = sudah berakhir; tanpa hari = masa berlaku tidak diubah)")


def main() -> None:
    args = sys.argv[1:]
    if len(args) not in (2, 3) or args[1] not in TIER_RANK:
        _usage()
        return
    days = None
    if len(args) == 3:
        try:
            days = float(args[2])
        except ValueError:
            _usage()
            return
    email, tier = args[0].strip().lower(), args[1]
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            print(f"Akun {email} belum terdaftar. Daftar dulu lewat halaman registrasi.")
            return
        user.tier = tier
        if days is not None:
            user.tier_expires_at = None if tier == "free" else datetime.utcnow() + timedelta(days=days)
            user.expiry_reminded_for = None
            user.expiry_notified_for = None
        db.commit()
        if days is not None and tier != "free":
            print(f"Tingkatan {email} sekarang: {tier}, berakhir {user.tier_expires_at:%Y-%m-%d %H:%M} UTC. Muat ulang halaman agar terbaca di aplikasi.")
        else:
            print(f"Tingkatan {email} sekarang: {tier}. Muat ulang halaman agar terbaca di aplikasi.")


if __name__ == "__main__":
    main()
