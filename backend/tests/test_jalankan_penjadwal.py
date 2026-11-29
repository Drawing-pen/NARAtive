from datetime import datetime, timedelta

from app.tools import jalankan_penjadwal


class TestJalankanPenjadwal:
    def test_prints_what_was_sent(self, monkeypatch, capsys):
        monkeypatch.setattr(jalankan_penjadwal.scheduler, "run_once", lambda: {"reminders_sent": 2, "expired_notices_sent": 1, "payments_checked": 3})
        jalankan_penjadwal.main()
        out = capsys.readouterr().out
        assert "Pengingat terkirim: 2" in out and "Email paket berakhir terkirim: 1" in out and "Pembayaran diperiksa: 3" in out

    def test_really_sends_the_due_emails(self, make_user, outbox, capsys):
        make_user("middle", expires_at=datetime.utcnow() + timedelta(days=2))
        make_user("high", expires_at=datetime.utcnow() - timedelta(hours=1))
        jalankan_penjadwal.main()
        out = capsys.readouterr().out
        assert "Pengingat terkirim: 1" in out and "Email paket berakhir terkirim: 1" in out
        assert len(outbox) == 2

    def test_nothing_due_sends_nothing(self, make_user, outbox, capsys):
        make_user("middle", expires_at=datetime.utcnow() + timedelta(days=20))
        jalankan_penjadwal.main()
        assert outbox == [] and "Pengingat terkirim: 0" in capsys.readouterr().out


class TestEmailsAreDeliveredBeforeTheProcessEnds:
    def test_wait_all_blocks_until_every_delivery_has_finished(self, monkeypatch):
        import time

        from app.core.config import settings
        from app.services import mailer

        done = []
        monkeypatch.setattr(settings, "smtp_host", "smtp.contoh.test")
        monkeypatch.setattr(mailer, "_deliver", lambda msg: (time.sleep(0.2), done.append(msg["To"])))
        monkeypatch.setattr(mailer, "_sending", [])
        mailer.send("a@example.com", "Judul", "Isi")
        mailer.send("b@example.com", "Judul", "Isi")
        assert done == []
        assert mailer.wait_all(5) == 2
        assert sorted(done) == ["a@example.com", "b@example.com"]

    def test_wait_all_with_nothing_pending_returns_at_once(self, monkeypatch):
        from app.services import mailer

        monkeypatch.setattr(mailer, "_sending", [])
        assert mailer.wait_all(5) == 0

    def test_finished_deliveries_are_forgotten(self, monkeypatch):
        from app.core.config import settings
        from app.services import mailer

        monkeypatch.setattr(settings, "smtp_host", "smtp.contoh.test")
        monkeypatch.setattr(mailer, "_deliver", lambda msg: None)
        monkeypatch.setattr(mailer, "_sending", [])
        mailer.send("a@example.com", "Judul", "Isi")
        mailer.wait_all(5)
        mailer.send("b@example.com", "Judul", "Isi")
        assert len(mailer._sending) <= 2
        mailer.wait_all(5)
        assert mailer._sending == []

    def test_without_smtp_nothing_is_started_or_waited_for(self, monkeypatch):
        from app.core.config import settings
        from app.services import mailer

        monkeypatch.setattr(settings, "smtp_host", "")
        monkeypatch.setattr(mailer, "_sending", [])
        mailer.send("a@example.com", "Judul", "Isi")
        assert mailer._sending == [] and mailer.wait_all(1) == 0

    def test_the_job_runner_waits_for_the_mail_threads(self, make_user, monkeypatch, capsys):
        from app.services import mailer

        waited = []
        monkeypatch.setattr(mailer, "wait_all", lambda timeout=60.0: waited.append(timeout) or 0)
        monkeypatch.setattr(jalankan_penjadwal.scheduler, "run_once", lambda: {"reminders_sent": 0, "expired_notices_sent": 0, "payments_checked": 0})
        jalankan_penjadwal.main()
        assert len(waited) == 1
