import json
import logging
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from app.core.config import settings
from app.db import models
from app.services import admin_stats, payments
from tests.test_admin import URL, admin  # noqa: F401
from tests.test_billing import SERVER_KEY, checkout, make_tx, notification, past


@pytest.fixture
def user(make_user):
    return make_user("free")


@pytest.fixture
def gateway(monkeypatch):
    state = SimpleNamespace(asked=[], reply={"transaction_status": "settlement", "gross_amount": "29000.00", "payment_type": "qris"}, error=None)

    def fake(order_id):
        state.asked.append(order_id)
        if state.error:
            raise state.error
        return state.reply

    monkeypatch.setattr(settings, "midtrans_server_key", SERVER_KEY)
    monkeypatch.setattr(payments, "fetch_status", fake)
    return state


def events(db, tx):
    db.expire_all()
    return db.query(models.PaymentEvent).filter_by(transaction_id=tx.id).order_by(models.PaymentEvent.id).all()


def kinds(db, tx):
    return [e.source for e in events(db, tx)]


SEQ = [0]


def next_id():
    SEQ[0] += 1
    return f"NAR-E-{SEQ[0]:06d}"


def old(db, user, days=1, **kw):
    tx = make_tx(db, user, provider="midtrans", order_id=next_id(), **kw)
    tx.created_at = datetime.utcnow() - timedelta(days=days)
    db.commit()
    return tx


class TestRecording:
    def test_creating_an_order_is_recorded(self, client, db, auth, user):
        order = checkout(client, auth, user).json()["order_id"]
        tx = db.query(models.Transaction).filter_by(order_id=order).one()
        [event] = events(db, tx)
        assert event.source == "checkout" and event.note == "Pesanan dibuat (Virtual Account)" and event.actor_id is None

    def test_a_snap_order_says_so(self, client, db, auth, user):
        client.post("/billing/checkout", json={"kind": "upgrade", "plan": "middle"}, headers=auth(user))
        [event] = db.query(models.PaymentEvent).all()
        assert event.note == "Pesanan dibuat (Snap)"

    def test_a_valid_notification_is_recorded_with_the_gateway_facts(self, client, db, user, gateway):
        tx = make_tx(db, user, provider="midtrans")
        client.post("/billing/midtrans/notification", json=notification(tx.order_id, "pending", payment_type="gopay"))
        [event] = events(db, tx)
        assert (event.source, event.note, event.gateway_status, event.gateway_amount, event.payment_type) == ("webhook", "Notifikasi diterima", "pending", 29000, "gopay")

    def test_a_settlement_notification_records_the_notification_then_the_payment(self, client, db, user, gateway, outbox):
        tx = make_tx(db, user, provider="midtrans")
        client.post("/billing/midtrans/notification", json=notification(tx.order_id, "settlement", payment_type="qris"))
        got = events(db, tx)
        assert [(e.source, e.note) for e in got] == [("webhook", "Notifikasi diterima"), ("webhook", "Pembayaran dicatat berhasil")]
        assert got[1].payment_type == "qris" and got[1].gateway_status == "settlement"

    def test_a_repeated_settlement_notification_adds_only_the_notification(self, client, db, user, gateway, outbox):
        tx = make_tx(db, user, provider="midtrans")
        for _ in range(2):
            client.post("/billing/midtrans/notification", json=notification(tx.order_id, "settlement"))
        assert [e.note for e in events(db, tx)].count("Pembayaran dicatat berhasil") == 1

    def test_a_notification_with_a_wrong_signature_leaves_no_trace(self, client, db, user, gateway):
        tx = make_tx(db, user, provider="midtrans")
        bad = notification(tx.order_id, "settlement")
        bad["signature_key"] = "0" * 128
        client.post("/billing/midtrans/notification", json=bad)
        assert events(db, tx) == []

    def test_a_wrong_amount_in_a_notification_is_recorded_once(self, client, db, user, gateway):
        tx = make_tx(db, user, provider="midtrans")
        for _ in range(2):
            assert client.post("/billing/midtrans/notification", json=notification(tx.order_id, "settlement", gross="1000.00")).status_code == 400
        rejected = [e for e in events(db, tx) if e.note == "Ditolak: nominal tidak cocok"]
        assert len(rejected) == 1 and rejected[0].gateway_amount == 1000

    def test_a_status_change_from_a_notification_is_recorded(self, client, db, user, gateway):
        tx = make_tx(db, user, provider="midtrans")
        client.post("/billing/midtrans/notification", json=notification(tx.order_id, "expire"))
        assert [e.note for e in events(db, tx)] == ["Notifikasi diterima", "Status berubah menjadi expired"]

    def test_a_payment_found_by_reading_is_recorded_as_reconcile(self, client, db, auth, user, gateway, outbox):
        tx = make_tx(db, user, provider="midtrans")
        client.get(f"/billing/transactions/{tx.order_id}", headers=auth(user))
        [event] = events(db, tx)
        assert event.source == "reconcile" and event.note == "Pembayaran dicatat berhasil" and event.payment_type == "qris"

    def test_a_status_change_found_by_reading_is_recorded(self, client, db, auth, user, gateway):
        tx = make_tx(db, user, provider="midtrans")
        gateway.reply = {"transaction_status": "deny", "gross_amount": "29000.00"}
        client.get(f"/billing/transactions/{tx.order_id}", headers=auth(user))
        [event] = events(db, tx)
        assert event.source == "reconcile" and event.note == "Status berubah menjadi failed"

    def test_reading_with_no_change_records_nothing(self, client, db, auth, user, gateway):
        tx = make_tx(db, user, provider="midtrans")
        gateway.reply = {"transaction_status": "pending", "gross_amount": "29000.00"}
        client.get(f"/billing/transactions/{tx.order_id}", headers=auth(user))
        client.get(f"/billing/transactions/{tx.order_id}", headers=auth(user))
        assert events(db, tx) == []

    def test_a_gateway_failure_records_nothing(self, client, db, auth, user, gateway):
        tx = make_tx(db, user, provider="midtrans")
        gateway.error = payments.PaymentError("mati")
        client.get(f"/billing/transactions/{tx.order_id}", headers=auth(user))
        assert events(db, tx) == []

    def test_a_rejected_amount_found_by_reading_is_recorded_once_not_per_visit(self, client, db, auth, user, gateway):
        tx = make_tx(db, user, provider="midtrans")
        gateway.reply = {"transaction_status": "settlement", "gross_amount": "1000.00"}
        for _ in range(3):
            client.get(f"/billing/transactions/{tx.order_id}", headers=auth(user))
        got = events(db, tx)
        assert len(got) == 1 and got[0].note == "Ditolak: nominal Midtrans 1000 berbeda dari pesanan 29000"

    def test_an_order_running_out_of_time_is_recorded(self, client, db, auth, user):
        tx = make_tx(db, user, provider="simulated", expires_at=past())
        client.get(f"/billing/transactions/{tx.order_id}", headers=auth(user))
        [event] = events(db, tx)
        assert event.source == "expire" and event.note == "Melewati batas waktu pembayaran"

    def test_a_cancellation_is_recorded(self, client, db, auth, user):
        tx = make_tx(db, user)
        client.post(f"/billing/transactions/{tx.order_id}/cancel", headers=auth(user))
        assert kinds(db, tx) == ["cancel"] and events(db, tx)[0].note == "Dibatalkan pengguna"

    def test_a_simulated_payment_is_recorded_with_its_own_source(self, client, db, auth, user):
        tx = make_tx(db, user)
        client.post(f"/billing/transactions/{tx.order_id}/simulate-pay", headers=auth(user))
        assert kinds(db, tx) == ["simulate"]

    def test_every_press_of_check_status_is_recorded_with_the_resulting_status(self, client, db, auth, user, gateway):
        tx = old(db, user, 1, status="expired")
        gateway.reply = {"transaction_status": "expire", "gross_amount": "29000.00"}
        client.post(f"/billing/transactions/{tx.order_id}/check", headers=auth(user))
        client.post(f"/billing/transactions/{tx.order_id}/check", headers=auth(user))
        notes = [e.note for e in events(db, tx)]
        assert notes == ["Diperiksa pengguna; status sekarang expired"] * 2

    def test_a_payment_found_by_the_users_check_is_recorded_as_user_check(self, client, db, auth, user, gateway, outbox):
        tx = old(db, user, 1, status="expired")
        client.post(f"/billing/transactions/{tx.order_id}/check", headers=auth(user))
        got = events(db, tx)
        assert [e.source for e in got] == ["user_check", "user_check"]
        assert got[0].note == "Pembayaran dicatat berhasil" and got[1].note == "Diperiksa pengguna; status sekarang paid"

    def test_events_hold_no_account_number_or_secrets(self, client, db, auth, user, gateway, outbox):
        tx = make_tx(db, user, provider="midtrans")
        client.post("/billing/midtrans/notification", json=notification(tx.order_id, "settlement"))
        dumped = json.dumps([(e.source, e.note, e.gateway_status, e.payment_type) for e in events(db, tx)])
        assert tx.va_number not in dumped and SERVER_KEY not in dumped and "signature" not in dumped.lower()

    def test_a_long_note_is_cut_to_the_column_size(self, db, user):
        from app.services import billing

        tx = make_tx(db, user)
        billing.record(db, tx, "reconcile", "x" * 400)
        db.commit()
        assert len(events(db, tx)[0].note) == 255


class TestAdminTimeline:
    def inspect(self, client, auth, admin, tx):
        return client.get(f"/admin/payments/{tx.order_id}", headers=auth(admin)).json()

    def test_the_timeline_is_oldest_first_with_clear_fields(self, client, db, auth, admin, user, gateway, outbox):
        tx = make_tx(db, user, provider="midtrans")
        client.post("/billing/midtrans/notification", json=notification(tx.order_id, "settlement", payment_type="gopay"))
        data = self.inspect(client, auth, admin, tx)
        assert [e["source"] for e in data["events"]] == ["webhook", "webhook"]
        last = data["events"][-1]
        assert last["note"] == "Pembayaran dicatat berhasil" and last["gateway_status"] == "settlement" and last["amount"] == 29000
        assert last["method"] == "GoPay" and last["by_admin"] is False and "at" in last

    def test_an_order_without_events_has_an_empty_timeline(self, client, db, auth, admin, user, gateway):
        tx = make_tx(db, user, provider="midtrans")
        assert self.inspect(client, auth, admin, tx)["events"] == []

    def test_looking_never_adds_an_event(self, client, db, auth, admin, user, gateway):
        tx = make_tx(db, user, provider="midtrans")
        self.inspect(client, auth, admin, tx)
        self.inspect(client, auth, admin, tx)
        assert events(db, tx) == []

    def test_a_synchronisation_is_recorded_with_the_admin_marked(self, client, db, auth, admin, user, gateway, outbox):
        tx = old(db, user, 30, status="expired")
        data = client.post(f"/admin/payments/{tx.order_id}/sync", headers=auth(admin)).json()
        assert data["applied"] is True
        got = events(db, tx)
        assert [e.source for e in got] == ["admin_sync"] and got[0].actor_id == admin.id
        assert data["events"][-1]["by_admin"] is True and data["events"][-1]["note"] == "Pembayaran dicatat berhasil"

    def test_a_synchronisation_that_applies_nothing_is_recorded_too(self, client, db, auth, admin, user, gateway):
        tx = make_tx(db, user, provider="midtrans")
        gateway.reply = {"transaction_status": "pending", "gross_amount": "29000.00"}
        data = client.post(f"/admin/payments/{tx.order_id}/sync", headers=auth(admin)).json()
        assert data["applied"] is False
        [event] = events(db, tx)
        assert event.source == "admin_sync" and event.note.startswith("Sinkronisasi dicoba tetapi tidak diterapkan") and event.actor_id == admin.id
        assert data["events"][-1]["by_admin"] is True

    def test_the_buyer_is_in_the_reply(self, client, db, auth, admin, user, gateway):
        tx = make_tx(db, user, provider="midtrans")
        data = self.inspect(client, auth, admin, tx)
        assert (data["buyer_name"], data["buyer_email"]) == (user.name, user.email)


def listing(client, auth, admin, **params):
    res = client.get("/admin/payments", params=params, headers=auth(admin))
    assert res.status_code == 200, res.text
    return res.json()


def tx_at(db, user, created, *, status="pending", amount=29_000, kind="upgrade", plan="middle", provider="midtrans", **kw):
    row = make_tx(db, user, kind=kind, plan=plan, amount=amount, provider=provider, status=status, order_id=next_id(), **kw)
    row.created_at = created
    if status == "paid":
        row.paid_at = created
    db.commit()
    return row


class TestAdminList:
    def test_access(self, client, auth, make_user):
        assert client.get("/admin/payments").status_code == 401
        assert client.get("/admin/payments", headers=auth(make_user())).status_code == 403

    @pytest.mark.parametrize("params", [{"status": "aneh"}, {"limit": 0}, {"limit": 101}, {"month": 5}, {"year": 1999}, {"year": 2026, "month": 13}])
    def test_invalid_parameters_are_refused(self, client, auth, admin, params):
        assert client.get("/admin/payments", params=params, headers=auth(admin)).status_code == 422

    def test_an_empty_list(self, client, auth, admin):
        assert listing(client, auth, admin) == {"total": 0, "items": []}

    def test_every_field_of_a_row(self, client, db, auth, admin, make_user):
        buyer = make_user("free", email="pembeli@example.com")
        buyer.name = "Pembeli Uji"
        db.commit()
        row = tx_at(db, buyer, datetime.utcnow() - timedelta(minutes=45), amount=59_000, plan="high")
        [item] = listing(client, auth, admin)["items"]
        assert item["order_id"] == row.order_id and item["kind"] == "upgrade" and item["plan"] == "high" and item["amount"] == 59_000
        assert item["status"] == "pending" and item["provider"] == "midtrans" and item["quantity"] == 1
        assert (item["buyer_name"], item["buyer_email"]) == ("Pembeli Uji", "pembeli@example.com")
        assert item["waiting_minutes"] in (45, 46) and item["overdue"] is False and item["paid_at"] is None

    def test_newest_first(self, client, db, auth, admin, user):
        a = tx_at(db, user, datetime(2026, 10, 1))
        b = tx_at(db, user, datetime(2026, 10, 3))
        c = tx_at(db, user, datetime(2026, 10, 2))
        assert [i["order_id"] for i in listing(client, auth, admin)["items"]] == [b.order_id, c.order_id, a.order_id]

    @pytest.mark.parametrize("status", ["pending", "paid", "failed", "expired", "cancelled"])
    def test_filtering_by_status(self, client, db, auth, admin, user, status):
        for s in ("pending", "paid", "failed", "expired", "cancelled"):
            tx_at(db, user, datetime(2026, 10, 1), status=s)
        data = listing(client, auth, admin, status=status)
        assert data["total"] == 1 and [i["status"] for i in data["items"]] == [status]

    def test_the_limit_cuts_the_rows_but_not_the_total(self, client, db, auth, admin, user):
        for day in range(1, 8):
            tx_at(db, user, datetime(2026, 10, day))
        data = listing(client, auth, admin, limit=3)
        assert data["total"] == 7 and len(data["items"]) == 3

    def test_the_default_limit_is_fifty(self, client, db, auth, admin, user):
        for n in range(53):
            tx_at(db, user, datetime(2026, 10, 1) + timedelta(minutes=n))
        data = listing(client, auth, admin)
        assert data["total"] == 53 and len(data["items"]) == 50

    def test_a_month_selects_by_creation_time_with_boundaries(self, client, db, auth, admin, user):
        inside = [tx_at(db, user, datetime(2026, 10, 1, 0, 0, 0)), tx_at(db, user, datetime(2026, 10, 31, 23, 59, 59))]
        tx_at(db, user, datetime(2026, 9, 30, 23, 59, 59))
        tx_at(db, user, datetime(2026, 11, 1, 0, 0, 0))
        data = listing(client, auth, admin, year=2026, month=10)
        assert data["total"] == 2 and {i["order_id"] for i in data["items"]} == {t.order_id for t in inside}

    def test_a_year_selects_the_whole_calendar_year(self, client, db, auth, admin, user):
        tx_at(db, user, datetime(2026, 1, 1))
        tx_at(db, user, datetime(2026, 12, 31, 23, 59, 59))
        tx_at(db, user, datetime(2025, 12, 31, 23, 59, 59))
        tx_at(db, user, datetime(2027, 1, 1))
        assert listing(client, auth, admin, year=2026)["total"] == 2

    def test_the_status_and_the_period_combine(self, client, db, auth, admin, user):
        tx_at(db, user, datetime(2026, 10, 5), status="failed")
        tx_at(db, user, datetime(2026, 10, 6), status="paid")
        tx_at(db, user, datetime(2026, 9, 6), status="failed")
        assert listing(client, auth, admin, status="failed", year=2026, month=10)["total"] == 1

    def test_a_pending_order_past_its_time_is_overdue(self, client, db, auth, admin, user):
        tx_at(db, user, datetime.utcnow() - timedelta(hours=30), expires_at=datetime.utcnow() - timedelta(hours=6))
        tx_at(db, user, datetime.utcnow() - timedelta(minutes=5))
        flags = {i["order_id"]: i["overdue"] for i in listing(client, auth, admin)["items"]}
        assert sorted(flags.values()) == [False, True]

    def test_only_pending_orders_have_a_waiting_time_and_can_be_overdue(self, client, db, auth, admin, user):
        tx_at(db, user, datetime.utcnow() - timedelta(hours=30), status="expired", expires_at=datetime.utcnow() - timedelta(hours=6))
        [item] = listing(client, auth, admin)["items"]
        assert item["waiting_minutes"] is None and item["overdue"] is False

    def test_the_method_is_the_payment_method_or_the_bank_or_empty(self, client, db, auth, admin, user):
        a = tx_at(db, user, datetime(2026, 10, 1), status="paid")
        a.payment_method = "QRIS"
        b = tx_at(db, user, datetime(2026, 10, 2), provider="simulated")
        c = tx_at(db, user, datetime(2026, 10, 3), provider="midtrans")
        c.bank, c.va_number = None, None
        db.commit()
        methods = {i["order_id"]: i["method"] for i in listing(client, auth, admin)["items"]}
        assert methods == {a.order_id: "QRIS", b.order_id: "Virtual Account BCA", c.order_id: None}

    def test_rows_never_carry_account_numbers_or_internal_ids(self, client, db, auth, admin, user):
        row = tx_at(db, user, datetime(2026, 10, 1))
        raw = json.dumps(listing(client, auth, admin))
        assert row.va_number not in raw
        for key in ('"user_id"', '"va_number"', '"bank"', '"snap_token"', '"id"'):
            assert key not in raw

    def test_the_overview_stays_free_of_identity(self, client, db, auth, admin, make_user):
        buyer = make_user("free", email="rahasia.sekali@example.com")
        tx_at(db, buyer, datetime.utcnow() - timedelta(minutes=5))
        raw = json.dumps(client.get(URL, headers=auth(admin)).json())
        assert "rahasia.sekali" not in raw and '"email"' not in raw and '"order_id"' not in raw

    def test_the_service_function_matches_the_endpoint(self, db, user):
        tx_at(db, user, datetime(2026, 10, 1))
        assert admin_stats.payments_list(db)["total"] == 1
