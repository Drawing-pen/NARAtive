from app.services import mailer, scheduler


def main() -> None:
    hasil = scheduler.run_once()
    mailer.wait_all()
    print(f"Pengingat terkirim: {hasil['reminders_sent']}")
    print(f"Email paket berakhir terkirim: {hasil['expired_notices_sent']}")
    print(f"Pembayaran diperiksa: {hasil['payments_checked']}")


if __name__ == "__main__":
    main()
