import sys
from datetime import datetime, timedelta

from app.services import reminders
from app.tools import atur_tier


def run(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["atur_tier", *args])
    atur_tier.main()


class TestAturTier:
    def test_two_arguments_only_change_the_tier(self, monkeypatch, make_user, db):
        expires = datetime.utcnow() + timedelta(days=9)
        user = make_user("middle", expires_at=expires, email="aku@example.com")
        run(monkeypatch, "Aku@Example.com", "high")
        db.refresh(user)
        assert user.tier == "high" and user.tier_expires_at == expires

    def test_days_set_the_expiry_from_now(self, monkeypatch, make_user, db):
        user = make_user("free", email="aku@example.com")
        before = datetime.utcnow()
        run(monkeypatch, "aku@example.com", "middle", "2.5")
        db.refresh(user)
        assert user.tier == "middle"
        assert before + timedelta(days=2.5) <= user.tier_expires_at <= datetime.utcnow() + timedelta(days=2.5)

    def test_a_negative_number_of_days_expires_the_plan_so_the_account_is_standard_again(self, monkeypatch, make_user, db):
        user = make_user("free", email="aku@example.com")
        run(monkeypatch, "aku@example.com", "high", "-1")
        db.refresh(user)
        assert user.tier == "high" and user.paid_tier == "free" and user.access_tier == "free"

    def test_the_standard_tier_clears_the_expiry(self, monkeypatch, make_user, db):
        user = make_user("middle", expires_at=datetime.utcnow() + timedelta(days=5), email="aku@example.com")
        run(monkeypatch, "aku@example.com", "free", "10")
        db.refresh(user)
        assert user.tier == "free" and user.tier_expires_at is None

    def test_setting_days_allows_the_reminder_to_be_sent_again(self, monkeypatch, make_user, db):
        user = make_user("middle", expires_at=datetime.utcnow() + timedelta(days=2), email="aku@example.com")
        user.expiry_reminded_for = user.tier_expires_at
        db.commit()
        run(monkeypatch, "aku@example.com", "middle", "2")
        db.refresh(user)
        assert user.expiry_reminded_for is None

    def test_an_account_two_days_from_expiry_gets_a_reminder(self, monkeypatch, make_user, db, outbox):
        make_user("free", email="aku@example.com")
        run(monkeypatch, "aku@example.com", "middle", "2")
        assert reminders.send_due(db) == 1

    def test_not_a_number_prints_usage_and_changes_nothing(self, monkeypatch, make_user, db, capsys):
        user = make_user("free", email="aku@example.com")
        run(monkeypatch, "aku@example.com", "high", "besok")
        db.refresh(user)
        assert user.tier == "free" and "Pemakaian" in capsys.readouterr().out

    def test_unknown_tier_or_wrong_argument_count_prints_usage(self, monkeypatch, make_user, db, capsys):
        make_user("free", email="aku@example.com")
        run(monkeypatch, "aku@example.com", "platinum")
        run(monkeypatch, "aku@example.com")
        run(monkeypatch, "aku@example.com", "high", "1", "2")
        assert capsys.readouterr().out.count("Pemakaian") == 3

    def test_unknown_account_is_reported(self, monkeypatch, db, capsys):
        run(monkeypatch, "tidak.ada@example.com", "high", "3")
        assert "belum terdaftar" in capsys.readouterr().out

    def test_setting_days_also_allows_the_expiry_notice_to_be_sent_again(self, monkeypatch, make_user, db):
        user = make_user("middle", expires_at=datetime.utcnow() - timedelta(hours=2), email="aku@example.com")
        user.expiry_notified_for = user.tier_expires_at
        db.commit()
        run(monkeypatch, "aku@example.com", "middle", "-1")
        db.refresh(user)
        assert user.expiry_notified_for is None
