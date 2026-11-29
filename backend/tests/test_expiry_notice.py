from datetime import datetime, timedelta

import pytest

from app.core.config import settings
from app.db import models
from app.services import email_templates, reminders, scheduler

SECRET = "rahasia-cron-uji"
HEADERS = {"X-Cron-Secret": SECRET}


@pytest.fixture(autouse=True)
def cron(monkeypatch):
    monkeypatch.setattr(settings, "cron_secret", SECRET)


def ended(make_user, hours_ago, tier="middle", **kw):
    return make_user(tier, expires_at=datetime.utcnow() - timedelta(hours=hours_ago), **kw)


def reloaded(db, user):
    db.expire_all()
    return db.get(models.User, user.id)


def notices(outbox):
    return [m for m in outbox if "sudah habis" in m["subject"]]


class TestWhoIsTold:
    def test_a_plan_that_ended_today_gets_an_email(self, db, make_user, outbox):
        user = ended(make_user, 2, email="aku@example.com")
        assert reminders.send_expired(db) == 1
        [mail] = notices(outbox)
        assert mail["to"] == "aku@example.com"
        assert mail["subject"] == "Paket Middle NARAtive-mu sudah habis, akunmu kembali ke Standard"
        assert reloaded(db, user).expiry_notified_for == user.tier_expires_at

    def test_high_plans_are_told_with_their_own_name(self, db, make_user, outbox):
        ended(make_user, 2, tier="high")
        reminders.send_expired(db)
        assert notices(outbox)[0]["subject"].startswith("Paket High")

    def test_a_plan_still_running_is_not_told(self, db, make_user, outbox):
        make_user("middle", expires_at=datetime.utcnow() + timedelta(hours=1))
        assert reminders.send_expired(db) == 0 and notices(outbox) == []

    def test_a_plan_ending_exactly_now_counts_as_ended(self, db, make_user, outbox):
        moment = datetime.utcnow()
        make_user("middle", expires_at=moment)
        assert reminders.send_expired(db, now=moment) == 1

    def test_standard_accounts_are_never_told(self, db, make_user, outbox):
        make_user("free", expires_at=datetime.utcnow() - timedelta(hours=2))
        assert reminders.send_expired(db) == 0

    def test_accounts_without_an_expiry_are_never_told(self, db, make_user, outbox):
        make_user("middle")
        assert reminders.send_expired(db) == 0

    def test_suspended_accounts_are_not_emailed(self, db, make_user, outbox):
        user = ended(make_user, 2)
        user.is_active = False
        db.commit()
        assert reminders.send_expired(db) == 0

    def test_deleted_accounts_are_not_emailed(self, db, make_user, outbox):
        user = ended(make_user, 2)
        user.deleted_at = datetime.utcnow()
        db.commit()
        assert reminders.send_expired(db) == 0

    def test_two_accounts_are_both_told(self, db, make_user, outbox):
        ended(make_user, 3)
        ended(make_user, 5, tier="high")
        assert reminders.send_expired(db) == 2 and len(notices(outbox)) == 2


class TestTheSevenDayWindow:
    def test_just_inside_the_window_is_told(self, db, make_user, outbox):
        ended(make_user, 24 * 7 - 1)
        assert reminders.send_expired(db) == 1

    def test_exactly_seven_days_ago_is_not_told(self, db, make_user, outbox):
        moment = datetime.utcnow()
        make_user("middle", expires_at=moment - timedelta(days=7))
        assert reminders.send_expired(db, now=moment) == 0

    def test_long_expired_plans_are_left_alone_so_there_is_no_flood_of_old_emails(self, db, make_user, outbox):
        ended(make_user, 24 * 40)
        assert reminders.send_expired(db) == 0 and outbox == []


class TestOncePerExpiry:
    def test_running_twice_sends_once(self, db, make_user, outbox):
        ended(make_user, 2)
        reminders.send_expired(db)
        assert reminders.send_expired(db) == 0 and len(notices(outbox)) == 1

    def test_renewing_and_expiring_again_tells_again(self, db, make_user, outbox):
        user = ended(make_user, 2)
        reminders.send_expired(db)
        user = reloaded(db, user)
        user.tier_expires_at = datetime.utcnow() + timedelta(days=30)
        db.commit()
        assert reminders.send_expired(db) == 0
        user.tier_expires_at = datetime.utcnow() - timedelta(hours=1)
        db.commit()
        assert reminders.send_expired(db) == 1 and len(notices(outbox)) == 2

    def test_a_failed_send_does_not_mark_the_account_as_told(self, db, make_user, monkeypatch):
        user = ended(make_user, 2)

        def broken(*args, **kwargs):
            raise RuntimeError("smtp mati")

        monkeypatch.setattr(reminders.mailer, "send", broken)
        with pytest.raises(RuntimeError):
            reminders.send_expired(db)
        db.rollback()
        assert reloaded(db, user).expiry_notified_for is None

    def test_the_reminder_and_the_expiry_notice_are_tracked_separately(self, db, make_user, outbox):
        user = make_user("middle", expires_at=datetime.utcnow() + timedelta(days=2))
        assert reminders.send_due(db) == 1
        user.tier_expires_at = datetime.utcnow() - timedelta(hours=1)
        db.commit()
        assert reminders.send_expired(db) == 1
        refreshed = reloaded(db, user)
        assert refreshed.expiry_reminded_for is not None and refreshed.expiry_notified_for == refreshed.tier_expires_at

    def test_the_standard_tier_is_what_the_account_has_after_the_plan_ends(self, db, make_user):
        user = ended(make_user, 2)
        assert user.tier == "middle" and user.paid_tier == "free" and user.access_tier == "free"


class TestTheEmail:
    def test_says_the_plan_ended_and_the_account_is_standard_again(self, make_user):
        user = ended(make_user, 2)
        mail = email_templates.subscription_expired(user)
        assert "sudah habis" in mail.subject
        assert "kembali ke paket Standard" in mail.text
        assert "tidak dihapus" in mail.text
        assert "/berlangganan" in mail.text and "/berlangganan" in mail.html
        assert "Perpanjang paket" in mail.html
        assert user.name in mail.text and "WIB" in mail.text

    def test_shows_the_end_date_in_wib(self, make_user):
        user = make_user("high", expires_at=datetime(2026, 12, 1, 20, 0))
        mail = email_templates.subscription_expired(user)
        assert "02-12-2026" in mail.text and "Paket High" in mail.text

    def test_differs_from_the_reminder(self, make_user):
        user = ended(make_user, 2)
        assert email_templates.subscription_expired(user).subject != email_templates.subscription_reminder(user, 1).subject

    def test_the_subject_cannot_be_mistaken_for_a_reminder(self, make_user):
        assert "berakhir" not in email_templates.subscription_expired(ended(make_user, 2)).subject


class TestTheDailyEndpoint:
    def test_it_sends_the_expiry_notice_and_reports_it(self, client, db, make_user, outbox):
        ended(make_user, 2)
        res = client.post("/internal/daily", headers=HEADERS)
        assert res.status_code == 200
        assert res.json() == {"reminders_sent": 0, "expired_notices_sent": 1, "payments_checked": 0, "payments_paid": 0}
        assert len(notices(outbox)) == 1

    def test_calling_it_twice_is_harmless(self, client, db, make_user, outbox):
        ended(make_user, 2)
        client.post("/internal/daily", headers=HEADERS)
        assert client.post("/internal/daily", headers=HEADERS).json()["expired_notices_sent"] == 0
        assert len(notices(outbox)) == 1

    def test_one_call_can_do_both_kinds_of_email(self, client, db, make_user, outbox):
        make_user("middle", expires_at=datetime.utcnow() + timedelta(days=2))
        ended(make_user, 2, tier="high")
        res = client.post("/internal/daily", headers=HEADERS).json()
        assert res["reminders_sent"] == 1 and res["expired_notices_sent"] == 1


class TestTheScheduler:
    @pytest.fixture(autouse=True)
    def clean(self, monkeypatch):
        scheduler.stop()
        monkeypatch.setattr(scheduler, "_thread", None)
        yield
        scheduler.stop()

    def test_run_once_does_all_three_jobs(self, db, make_user, outbox):
        make_user("middle", expires_at=datetime.utcnow() + timedelta(days=2))
        ended(make_user, 2, tier="high")
        assert scheduler.run_once() == {"reminders_sent": 1, "expired_notices_sent": 1, "payments_checked": 0}

    def test_run_once_is_idempotent(self, db, make_user, outbox):
        ended(make_user, 2)
        scheduler.run_once()
        assert scheduler.run_once()["expired_notices_sent"] == 0 and len(notices(outbox)) == 1

    def test_a_failing_job_does_not_stop_the_others(self, db, make_user, outbox, monkeypatch):
        ended(make_user, 2)
        monkeypatch.setattr(scheduler.reminders, "send_due", lambda db: (_ for _ in ()).throw(RuntimeError("mati")))
        result = scheduler.run_once()
        assert result["reminders_sent"] == 0 and result["expired_notices_sent"] == 1

    def test_it_stays_off_by_default(self, monkeypatch):
        from app.core.config import Settings

        assert Settings(_env_file=None).scheduler_enabled is False
        monkeypatch.setattr(settings, "scheduler_enabled", False)
        assert scheduler.start() is False and scheduler._thread is None

    def test_the_default_interval_is_one_hour(self):
        from app.core.config import Settings

        assert Settings(_env_file=None).scheduler_interval_minutes == 60

    def test_enabled_it_starts_one_thread_only(self, monkeypatch):
        monkeypatch.setattr(settings, "scheduler_enabled", True)
        monkeypatch.setattr(scheduler, "FIRST_DELAY_SECONDS", 3600)
        assert scheduler.start() is True
        first = scheduler._thread
        assert first.is_alive() and first.daemon and first.name == "penjadwal-harian"
        assert scheduler.start() is False and scheduler._thread is first

    def test_the_first_run_waits_and_the_loop_repeats_at_the_interval(self, monkeypatch):
        waits, runs = [], []
        monkeypatch.setattr(scheduler, "FIRST_DELAY_SECONDS", 60)
        monkeypatch.setattr(settings, "scheduler_interval_minutes", 15)
        monkeypatch.setattr(scheduler, "run_once", lambda: runs.append(1))

        class Stop:
            def set(self):
                pass

            def clear(self):
                pass

            def wait(self, seconds):
                waits.append(seconds)
                return len(waits) >= 3

        monkeypatch.setattr(scheduler, "_stop", Stop())
        scheduler._loop()
        assert waits == [60, 900, 900] and len(runs) == 2

    def test_stopping_before_the_first_run_runs_nothing(self, monkeypatch):
        runs = []
        monkeypatch.setattr(scheduler, "run_once", lambda: runs.append(1))

        class Stop:
            def set(self):
                pass

            def clear(self):
                pass

            def wait(self, seconds):
                return True

        monkeypatch.setattr(scheduler, "_stop", Stop())
        scheduler._loop()
        assert runs == []

    def test_an_interval_of_zero_is_treated_as_one_minute(self, monkeypatch):
        waits = []
        monkeypatch.setattr(settings, "scheduler_interval_minutes", 0)
        monkeypatch.setattr(scheduler, "FIRST_DELAY_SECONDS", 1)
        monkeypatch.setattr(scheduler, "run_once", lambda: None)

        class Stop:
            def set(self):
                pass

            def clear(self):
                pass

            def wait(self, seconds):
                waits.append(seconds)
                return len(waits) >= 2

        monkeypatch.setattr(scheduler, "_stop", Stop())
        scheduler._loop()
        assert waits == [1, 60]
