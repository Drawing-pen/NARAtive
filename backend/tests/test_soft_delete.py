import json
from datetime import datetime, timedelta

import pytest

from app.db import models
from app.services import accounts
from tests.test_admin import URL, admin  # noqa: F401
from tests.test_billing import make_tx

PASSWORD = "sandi-uji-123"


@pytest.fixture
def user(make_user):
    return make_user("middle", expires_at=datetime.utcnow() + timedelta(days=10), email="pengguna.asli@example.com")


def remove(client, auth, user, password=PASSWORD):
    return client.request("DELETE", "/auth/me", json={"password": password}, headers=auth(user))


def stored(db, user_id):
    db.expire_all()
    return db.get(models.User, user_id)


def login(client, email, password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


class TestTheAccountRowStays:
    def test_it_is_anonymised_and_marked_deleted(self, client, db, auth, user):
        created = user.created_at
        uid = user.id
        assert remove(client, auth, user).status_code == 204
        row = stored(db, uid)
        assert row.name == "Akun terhapus" and row.email == f"akun-terhapus-{uid}@terhapus.invalid"
        assert row.deleted_at is not None and abs((datetime.utcnow() - row.deleted_at).total_seconds()) < 60
        assert row.is_active is False and row.role == "user" and row.created_at == created

    def test_the_paid_plan_is_forfeited(self, client, db, auth, user):
        user.extra_checks = 4
        db.commit()
        uid = user.id
        remove(client, auth, user)
        row = stored(db, uid)
        assert row.tier == "free" and row.tier_expires_at is None and row.extra_checks == 0

    def test_the_original_email_and_name_are_not_kept_anywhere_on_the_row(self, client, db, auth, user):
        uid = user.id
        remove(client, auth, user)
        row = stored(db, uid)
        assert "pengguna.asli" not in json.dumps([row.name, row.email, row.password_hash])

    def test_the_old_password_no_longer_opens_anything(self, client, db, auth, user):
        email, uid = user.email, user.id
        remove(client, auth, user)
        assert login(client, email).status_code == 401
        assert login(client, accounts.anonymous_email(uid)).status_code == 401

    def test_the_old_token_stops_working(self, client, auth, user):
        headers = auth(user)
        remove(client, auth, user)
        assert client.get("/auth/me", headers=headers).status_code == 401

    def test_the_same_email_can_register_again_as_a_separate_account(self, client, db, auth, user, outbox):
        email, old_id = user.email, user.id
        remove(client, auth, user)
        res = client.post("/auth/register", json={"name": "Baru", "email": email, "password": "kata-sandi-aman"})
        assert res.status_code in (200, 201, 202)
        assert stored(db, old_id).email != email
        assert db.query(models.User).filter_by(email=email).count() == 0 or db.query(models.User).filter_by(email=email).one().id != old_id

    def test_the_anonymous_email_is_unique_per_account(self, make_user):
        assert accounts.anonymous_email(1) != accounts.anonymous_email(2)

    def test_a_wrong_password_changes_nothing_and_logs_nothing(self, client, db, auth, user):
        res = remove(client, auth, user, password="bukan-sandiku")
        assert res.status_code == 400
        row = stored(db, user.id)
        assert row.deleted_at is None and row.is_active is True and row.email == "pengguna.asli@example.com"
        assert db.query(models.DeletionLog).count() == 0


class TestWhatIsKeptAndWhatGoes:
    def test_transactions_and_their_events_stay_and_still_point_to_the_row(self, client, db, auth, user):
        tx = make_tx(db, user, provider="midtrans", status="paid")
        db.add(models.PaymentEvent(transaction_id=tx.id, source="webhook", note="Notifikasi diterima"))
        db.commit()
        uid, order = user.id, tx.order_id
        remove(client, auth, user)
        db.expire_all()
        kept = db.query(models.Transaction).filter_by(order_id=order).one()
        assert kept.user_id == uid and kept.status == "paid"
        assert db.query(models.PaymentEvent).filter_by(transaction_id=kept.id).count() == 1

    def test_books_collections_quota_and_the_sensitivity_profile_are_deleted(self, client, db, auth, make_doc, user):
        make_doc(user, characters=["Budi"])
        db.add(models.UsageQuota(user_id=user.id, period="2026-11", used=2))
        db.commit()
        remove(client, auth, user)
        db.expire_all()
        for model in (models.Document, models.Chapter, models.Paragraph, models.Character, models.Collection, models.UsageQuota, models.SensitivityProfile):
            assert db.query(model).count() == 0, model.__name__

    def test_other_accounts_and_their_payments_are_untouched(self, client, db, auth, make_user, user):
        other = make_user("free")
        mine = make_tx(db, user, provider="midtrans", status="paid", order_id="NAR-S-mine")
        theirs = make_tx(db, other, provider="midtrans", status="paid", order_id="NAR-S-their")
        remove(client, auth, user)
        db.expire_all()
        assert db.get(models.User, other.id).deleted_at is None
        assert db.query(models.Transaction).filter_by(order_id=theirs.order_id).count() == 1
        assert db.query(models.Transaction).filter_by(order_id=mine.order_id).count() == 1

    def test_leftover_codes_for_the_old_email_are_removed(self, client, db, auth, user):
        db.add(models.EmailVerification(
            email=user.email, name="X", password_hash="x", code_hash="x" * 64,
            expires_at=datetime.utcnow() + timedelta(minutes=5), last_sent_at=datetime.utcnow(),
        ))
        db.commit()
        remove(client, auth, user)
        db.expire_all()
        assert db.query(models.EmailVerification).count() == 0


class TestDeletionLog:
    def test_an_account_deletion_is_logged_with_counts_and_no_identity(self, client, db, auth, make_doc, user):
        make_doc(user, title="Judul Rahasia Banget")
        make_doc(user, title="Lainnya")
        make_tx(db, user, provider="midtrans", status="paid", order_id="NAR-S-1")
        uid = user.id
        remove(client, auth, user)
        db.expire_all()
        [entry] = db.query(models.DeletionLog).all()
        assert (entry.kind, entry.user_id, entry.item_id) == ("account", uid, uid)
        assert entry.detail == "paket=middle; ebook=2; transaksi=1"
        assert abs((datetime.utcnow() - entry.created_at).total_seconds()) < 60
        dumped = json.dumps([entry.kind, entry.detail])
        assert "Judul Rahasia" not in dumped and "pengguna.asli" not in dumped

    def test_a_book_deletion_by_its_owner_is_logged_without_the_title(self, client, db, auth, make_doc, user):
        doc = make_doc(user, title="Judul Rahasia Banget")
        doc_id, owner_id = doc.id, user.id
        res = client.delete(f"/documents/{doc_id}", headers=auth(user))
        assert res.status_code == 204
        db.expire_all()
        [entry] = db.query(models.DeletionLog).all()
        assert (entry.kind, entry.user_id, entry.item_id) == ("document", owner_id, doc_id)
        assert entry.detail == "halaman=10; status=done; rating=General"
        assert "Judul Rahasia" not in entry.detail
        assert db.query(models.Document).count() == 0

    def test_a_book_without_a_rating_is_logged_with_a_dash(self, client, db, auth, make_doc, user):
        doc = make_doc(user, status="failed")
        doc.rating = None
        db.commit()
        client.delete(f"/documents/{doc.id}", headers=auth(user))
        db.expire_all()
        assert db.query(models.DeletionLog).one().detail == "halaman=10; status=failed; rating=-"

    def test_deleting_someone_elses_book_is_refused_and_not_logged(self, client, db, auth, make_user, make_doc, user):
        other = make_user("free")
        doc = make_doc(other)
        assert client.delete(f"/documents/{doc.id}", headers=auth(user)).status_code == 404
        assert db.query(models.DeletionLog).count() == 0 and db.query(models.Document).count() == 1

    def test_deleting_an_unknown_book_is_not_logged(self, client, db, auth, user):
        assert client.delete("/documents/99999", headers=auth(user)).status_code == 404
        assert db.query(models.DeletionLog).count() == 0

    def test_the_log_survives_the_account_and_has_no_foreign_key(self, client, db, auth, make_doc, user):
        make_doc(user)
        client.delete(f"/documents/{db.query(models.Document).one().id}", headers=auth(user))
        remove(client, auth, user)
        db.expire_all()
        assert db.query(models.DeletionLog).count() == 2
        assert not models.DeletionLog.__table__.foreign_keys


class TestAdminSeesTheRightNumbers:
    def numbers(self, client, auth, admin):
        return client.get(URL, headers=auth(admin)).json()

    def test_a_deleted_account_is_not_counted_among_the_users_but_is_counted_as_deleted(self, client, db, auth, admin, make_user, user):
        make_user("free")
        remove(client, auth, user)
        users = self.numbers(client, auth, admin)["users"]
        assert users["total"] == 1 and users["inactive"] == 0 and users["deleted"] == 1
        assert users["per_tier"] == {"free": 1, "middle": 0, "high": 0}

    def test_the_default_has_no_deleted_accounts(self, client, auth, admin, make_user):
        make_user("free")
        assert self.numbers(client, auth, admin)["users"]["deleted"] == 0

    def test_revenue_still_counts_the_payments_of_a_deleted_account(self, client, db, auth, admin, user):
        make_tx(db, user, provider="midtrans", status="paid", order_id="NAR-S-pay")
        row = db.query(models.Transaction).one()
        row.paid_at = datetime.utcnow()
        db.commit()
        remove(client, auth, user)
        revenue = self.numbers(client, auth, admin)["revenue"]
        assert revenue["paid_total"] == 29_000 and revenue["by_status"]["paid"] == 1

    def test_signups_do_not_count_a_deleted_account(self, client, auth, admin, user):
        before = self.numbers(client, auth, admin)["users"]["registered"]
        remove(client, auth, user)
        assert self.numbers(client, auth, admin)["users"]["registered"] == before - 1

    def test_the_payment_list_names_the_deletion_instead_of_a_person(self, client, db, auth, admin, user):
        tx = make_tx(db, user, provider="midtrans", status="paid", order_id="NAR-S-list")
        uid = user.id
        remove(client, auth, user)
        res = client.get("/admin/payments", headers=auth(admin))
        [item] = res.json()["items"]
        assert item["order_id"] == tx.order_id
        assert item["buyer_name"] == "Akun terhapus" and item["buyer_email"] == accounts.anonymous_email(uid)
        assert item["buyer_deleted_at"] is not None
        assert "pengguna.asli" not in res.text

    def test_a_live_buyer_has_no_deletion_time(self, client, db, auth, admin, user):
        make_tx(db, user, provider="midtrans", status="paid", order_id="NAR-S-live")
        [item] = client.get("/admin/payments", headers=auth(admin)).json()["items"]
        assert item["buyer_deleted_at"] is None and item["buyer_email"] == user.email

    def test_the_inspection_of_an_old_order_still_works_and_shows_the_deletion(self, client, db, auth, admin, user):
        tx = make_tx(db, user, provider="simulated", status="paid", order_id="NAR-S-old")
        db.add(models.PaymentEvent(transaction_id=tx.id, source="simulate", note="Pembayaran dicatat berhasil"))
        db.commit()
        remove(client, auth, user)
        data = client.get(f"/admin/payments/{tx.order_id}", headers=auth(admin)).json()
        assert data["buyer_name"] == "Akun terhapus" and data["buyer_deleted_at"] is not None
        assert [e["note"] for e in data["events"]] == ["Pembayaran dicatat berhasil"]
        assert "pengguna.asli" not in json.dumps(data)

    def test_the_overview_stays_free_of_identity(self, client, db, auth, admin, user):
        remove(client, auth, user)
        raw = json.dumps(client.get(URL, headers=auth(admin)).json())
        assert "pengguna.asli" not in raw and "terhapus.invalid" not in raw and '"email"' not in raw
