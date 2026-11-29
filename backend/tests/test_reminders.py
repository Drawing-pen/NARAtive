from datetime import datetime, timedelta

import pytest

from app.core.config import settings
from app.db import models
from app.services import billing, reminders
from tests.test_admin import URL, admin  # noqa: F401
from tests.test_billing import make_tx
from tests.test_payment_check import gateway, old_tx, stored  # noqa: F401

SECRET = "rahasia-cron-uji"
HEADERS = {"X-Cron-Secret": SECRET}


@pytest.fixture(autouse=True)
def cron(monkeypatch):
    monkeypatch.setattr(settings, "cron_secret", SECRET)


def subscriber(make_user, days, tier="middle", **kw):
    return make_user(tier, expires_at=datetime.utcnow() + timedelta(days=days), **kw)


def reloaded(db, user):
    db.expire_all()
    return db.get(models.User, user.id)


def reminders_in(outbox):
    return [m for m in outbox if "berakhir" in m["subject"]]


class TestWhoIsReminded:
    def test_a_plan_ending_within_three_days_is_reminded(self, db, make_user, outbox):
        user = subscriber(make_user, 2)
        assert reminders.send_due(db) == 1
        [mail] = reminders_in(outbox)
        assert mail["to"] == user.email and "Paket Middle" in mail["subject"]

    def test_the_window_is_three_days_inclusive(self, db, make_user, outbox):
        subscriber(make_user, 2.99)
        subscriber(make_user, 3.5)
        assert reminders.send_due(db) == 1

    def test_a_plan_with_more_time_left_is_not_reminded(self, db, make_user, outbox):
        subscriber(make_user, 10)
        assert reminders.send_due(db) == 0 and outbox == []

    def test_a_plan_that_already_ended_is_not_reminded(self, db, make_user, outbox):
        subscriber(make_user, -0.5)
        assert reminders.send_due(db) == 0 and outbox == []

    def test_a_free_account_is_not_reminded(self, db, make_user, outbox):
        make_user("free")
        assert reminders.send_due(db) == 0

    def test_a_plan_without_an_end_date_is_not_reminded(self, db, make_user, outbox):
        make_user("high")
        assert reminders.send_due(db) == 0

    def test_a_suspended_account_is_not_reminded(self, db, make_user, outbox):
        user = subscriber(make_user, 1)
        user.is_active = False
        db.commit()
        assert reminders.send_due(db) == 0

    def test_a_deleted_account_is_not_reminded(self, db, make_user, outbox):
        user = subscriber(make_user, 1)
        user.deleted_at = datetime.utcnow()
        db.commit()
        assert reminders.send_due(db) == 0

    def test_the_days_left_are_in_the_subject(self, db, make_user, outbox):
        subscriber(make_user, 2.5)
        reminders.send_due(db)
        assert reminders_in(outbox)[0]["subject"] == "Paket Middle NARAtive-mu berakhir 2 hari lagi"

    def test_the_high_plan_is_named(self, db, make_user, outbox):
        subscriber(make_user, 0.5, tier="high")
        reminders.send_due(db)
        assert reminders_in(outbox)[0]["subject"] == "Paket High NARAtive-mu berakhir hari ini"


class TestOncePerPeriod:
    def test_a_second_run_sends_nothing(self, db, make_user, outbox):
        subscriber(make_user, 2)
        assert reminders.send_due(db) == 1
        assert reminders.send_due(db) == 0 and len(reminders_in(outbox)) == 1

    def test_the_end_date_is_remembered(self, db, make_user):
        user = subscriber(make_user, 2)
        end = user.tier_expires_at
        reminders.send_due(db)
        assert reloaded(db, user).expiry_reminded_for == end

    def test_a_renewal_earns_a_new_reminder_later(self, db, make_user, outbox):
        user = subscriber(make_user, 2)
        reminders.send_due(db)
        user = reloaded(db, user)
        user.tier_expires_at = datetime.utcnow() + timedelta(days=32)
        db.commit()
        assert reminders.send_due(db) == 0
        user.tier_expires_at = datetime.utcnow() + timedelta(days=2)
        db.commit()
        assert reminders.send_due(db) == 1 and len(reminders_in(outbox)) == 2

    def test_paying_early_pushes_the_end_out_of_the_window(self, client, db, auth, make_user, outbox):
        user = subscriber(make_user, 2)
        tx = make_tx(db, user, order_id="NAR-R-renew")
        client.post(f"/billing/transactions/{tx.order_id}/simulate-pay", headers=auth(user))
        outbox.clear()
        assert reminders.send_due(db) == 0

    def test_the_run_can_be_given_a_clock(self, db, make_user, outbox):
        subscriber(make_user, 10)
        assert reminders.send_due(db, now=datetime.utcnow() + timedelta(days=8)) == 1


class TestTheDailyEndpoint:
    def call(self, client, headers=HEADERS):
        return client.post("/internal/daily", headers=headers)

    def test_without_a_configured_secret_it_does_not_exist(self, client, monkeypatch):
        monkeypatch.setattr(settings, "cron_secret", "")
        assert self.call(client).status_code == 404
        assert self.call(client, {"X-Cron-Secret": ""}).status_code == 404

    def test_a_missing_or_wrong_secret_is_refused(self, client):
        assert self.call(client, {}).status_code == 403
        assert self.call(client, {"X-Cron-Secret": "salah"}).status_code == 403

    def test_a_user_token_is_not_enough(self, client, auth, make_user):
        user = make_user("free")
        assert client.post("/internal/daily", headers=auth(user)).status_code == 403

    def test_it_reports_what_it_did(self, client, db, make_user, outbox):
        subscriber(make_user, 2)
        res = self.call(client)
        assert res.status_code == 200
        assert res.json() == {"reminders_sent": 1, "expired_notices_sent": 0, "payments_checked": 0, "payments_paid": 0}

    def test_calling_it_twice_is_harmless(self, client, db, make_user, outbox):
        subscriber(make_user, 2)
        self.call(client)
        assert self.call(client).json()["reminders_sent"] == 0 and len(reminders_in(outbox)) == 1

    def test_the_get_method_is_not_allowed(self, client):
        assert client.get("/internal/daily", headers=HEADERS).status_code == 405


class TestThePaymentSweep:
    def test_a_missed_payment_is_recorded(self, client, db, make_user, gateway, outbox):
        user = make_user("free")
        old_tx(db, user, 0, status="pending", order_id="NAR-W-pending")
        res = client.post("/internal/daily", headers=HEADERS).json()
        assert res["payments_checked"] == 1 and res["payments_paid"] == 1
        assert reloaded(db, user).tier == "middle"
        assert [m["subject"] for m in outbox if m["subject"].startswith("Invoice")] == ["Invoice NARAtive NAR-W-pending"]

    @pytest.mark.parametrize("status", ["expired", "cancelled", "failed"])
    def test_a_recent_final_order_is_looked_at_again(self, db, make_user, gateway, status):
        user = make_user("free")
        old_tx(db, user, 2, status=status, order_id=f"NAR-W-{status}")
        assert billing.sweep(db) == (1, 1)

    def test_an_order_older_than_seven_days_is_left_alone(self, db, make_user, gateway):
        user = make_user("free")
        old_tx(db, user, 8, status="expired", order_id="NAR-W-old")
        assert billing.sweep(db) == (0, 0) and gateway.asked == []

    def test_a_paid_order_is_not_asked_about(self, db, make_user, gateway):
        user = make_user("free")
        old_tx(db, user, 1, status="paid", order_id="NAR-W-paid")
        assert billing.sweep(db) == (0, 0) and gateway.asked == []

    def test_an_order_the_gateway_does_not_call_paid_is_checked_but_not_paid(self, db, make_user, gateway):
        user = make_user("free")
        gateway.reply = {"transaction_status": "pending", "gross_amount": "29000.00"}
        old_tx(db, user, 0, status="pending", order_id="NAR-W-still")
        assert billing.sweep(db) == (1, 0) and reloaded(db, user).tier == "free"

    def test_a_simulated_order_is_never_asked(self, db, make_user, gateway):
        user = make_user("free")
        make_tx(db, user, provider="simulated", status="pending", order_id="NAR-W-sim")
        assert billing.sweep(db) == (0, 0) and gateway.asked == []

    def test_without_midtrans_nothing_happens(self, db, make_user, gateway, monkeypatch):
        user = make_user("free")
        old_tx(db, user, 0, status="pending", order_id="NAR-W-none")
        monkeypatch.setattr(settings, "midtrans_server_key", "")
        assert billing.sweep(db) == (0, 0)

    def test_a_gateway_failure_does_not_stop_the_run(self, db, make_user, gateway):
        from app.services import payments

        user = make_user("free")
        old_tx(db, user, 0, status="pending", order_id="NAR-W-down")
        gateway.error = payments.PaymentError("mati")
        assert billing.sweep(db) == (1, 0)

    def test_a_different_amount_is_not_applied(self, db, make_user, gateway):
        user = make_user("free")
        gateway.reply = {"transaction_status": "settlement", "gross_amount": "1000.00"}
        old_tx(db, user, 0, status="pending", order_id="NAR-W-amount")
        assert billing.sweep(db) == (1, 0) and reloaded(db, user).tier == "free"

    def test_at_most_one_hundred_orders_newest_first(self, db, make_user, gateway):
        user = make_user("free")
        gateway.reply = {"transaction_status": "pending", "gross_amount": "29000.00"}
        for i in range(103):
            tx = make_tx(db, user, provider="midtrans", status="pending", order_id=f"NAR-W-{i:03d}")
            tx.created_at = datetime.utcnow() - timedelta(minutes=i)
        db.commit()
        assert billing.sweep(db)[0] == 100
        assert "NAR-W-000" in gateway.asked and "NAR-W-102" not in gateway.asked

    def test_the_sweep_is_recorded_as_a_reconcile_in_the_evidence(self, db, make_user, gateway):
        user = make_user("free")
        tx = old_tx(db, user, 0, status="pending", order_id="NAR-W-trace")
        billing.sweep(db)
        sources = [e.source for e in db.query(models.PaymentEvent).filter_by(transaction_id=tx.id)]
        assert "reconcile" in sources


class TestNeedsCheck:
    def numbers(self, client, auth, admin):
        return client.get(URL, headers=auth(admin)).json()["revenue"]["needs_check"]

    def test_it_is_zero_without_orders(self, client, auth, admin):
        assert self.numbers(client, auth, admin) == 0

    def test_a_waiting_order_past_its_deadline_counts(self, client, db, auth, admin, make_user):
        make_tx(db, make_user("free"), status="pending", order_id="NAR-N-late", expires_at=datetime.utcnow() - timedelta(hours=1))
        assert self.numbers(client, auth, admin) == 1

    def test_a_waiting_order_still_in_time_does_not(self, client, db, auth, admin, make_user):
        make_tx(db, make_user("free"), status="pending", order_id="NAR-N-fine")
        assert self.numbers(client, auth, admin) == 0

    def test_other_statuses_do_not(self, client, db, auth, admin, make_user):
        user = make_user("free")
        for status in ("paid", "expired", "cancelled", "failed"):
            make_tx(db, user, status=status, order_id=f"NAR-N-{status}", expires_at=datetime.utcnow() - timedelta(hours=1))
        assert self.numbers(client, auth, admin) == 0

    def test_an_admins_own_orders_do_not_count(self, client, db, auth, admin):
        make_tx(db, admin, status="pending", order_id="NAR-N-admin", expires_at=datetime.utcnow() - timedelta(hours=1))
        assert self.numbers(client, auth, admin) == 0

    def test_it_ignores_the_chosen_period(self, client, db, auth, admin, make_user):
        make_tx(db, make_user("free"), status="pending", order_id="NAR-N-any", expires_at=datetime.utcnow() - timedelta(hours=1))
        res = client.get(URL, params={"year": 2020}, headers=auth(admin)).json()
        assert res["revenue"]["needs_check"] == 1


class TestTheBillingEmailIsGone:
    def test_the_service_helpers_no_longer_exist(self):
        from app.services import email_templates

        assert not hasattr(billing, "send_instructions") and not hasattr(email_templates, "payment_instructions")
