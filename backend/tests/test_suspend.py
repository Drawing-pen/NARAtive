import json
from datetime import datetime, timedelta

import pytest

from app.db import models
from app.services import account_admin
from tests.test_admin import URL, admin  # noqa: F401
from tests.test_billing import make_tx

PASSWORD = "sandi-uji-123"
LOOKUP = "/admin/accounts/lookup"
AUDIT = "/admin/audit"
REASON = "Mengunggah konten yang melanggar aturan"


@pytest.fixture
def user(make_user):
    return make_user("middle", expires_at=datetime.utcnow() + timedelta(days=10), email="pengguna.asli@example.com")


def look(client, auth, admin, email):
    return client.post(LOOKUP, json={"email": email}, headers=auth(admin))


def suspend(client, auth, admin, user, reason=REASON):
    return client.post(f"/admin/accounts/{user.id}/suspend", json={"reason": reason}, headers=auth(admin))


def reactivate(client, auth, admin, user, body=None):
    return client.post(f"/admin/accounts/{user.id}/reactivate", json=body if body is not None else {"reason": "Sudah dijelaskan"}, headers=auth(admin))


def stored(db, user):
    db.expire_all()
    return db.get(models.User, user.id)


def login(client, email, password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


class TestMasking:
    @pytest.mark.parametrize("email,expected", [
        ("pengguna.asli@example.com", "p***i@e***.com"),
        ("ab@gmail.com", "a***@g***.com"),
        ("x@gmail.com", "x***@g***.com"),
        ("rana@kampus.ac.id", "r***a@k***.id"),
        ("tanpa-domain", "t***"),
    ])
    def test_emails_are_masked(self, email, expected):
        assert account_admin.mask_email(email) == expected

    @pytest.mark.parametrize("name,expected", [
        ("Rana Afifah Dzikro", "R*** A*** D***"),
        ("Budi", "B***"),
        ("  Siti   Aminah ", "S*** A***"),
        ("", ""),
    ])
    def test_names_are_masked(self, name, expected):
        assert account_admin.mask_name(name) == expected


class TestAccess:
    @pytest.mark.parametrize("method,url,body", [
        ("post", LOOKUP, {"email": "a@b.co"}),
        ("post", "/admin/accounts/1/suspend", {"reason": REASON}),
        ("post", "/admin/accounts/1/reactivate", {"reason": "x"}),
        ("get", AUDIT, None),
    ])
    def test_login_and_the_admin_role_are_required(self, client, auth, make_user, method, url, body):
        send = getattr(client, method)
        kwargs = {"json": body} if body is not None else {}
        assert send(url, **kwargs).status_code == 401
        assert send(url, headers=auth(make_user("high")), **kwargs).status_code == 403


class TestLookup:
    def test_an_exact_email_finds_the_account(self, client, auth, admin, user):
        body = look(client, auth, admin, "pengguna.asli@example.com").json()
        assert body["id"] == user.id and body["status"] == "active" and body["tier"] == "middle" and body["role"] == "user"
        assert body["masked_email"] == "p***i@e***.com" and body["masked_name"] == account_admin.mask_name(user.name) and body["masked_name"].startswith("P*** ")
        assert body["last_action"] is None and datetime.fromisoformat(body["created_at"]) <= datetime.utcnow()

    def test_case_and_spaces_do_not_matter(self, client, auth, admin, user):
        assert look(client, auth, admin, "  Pengguna.ASLI@Example.com ").json()["id"] == user.id

    def test_the_answer_never_holds_the_full_email_or_name(self, client, auth, admin, user):
        raw = look(client, auth, admin, user.email).text
        assert "pengguna.asli" not in raw and "Pengguna 1" not in raw and "example.com" not in raw

    def test_the_answer_holds_nothing_else_about_the_person(self, client, db, auth, admin, user, make_doc):
        make_doc(user, title="Judul Rahasia")
        make_tx(db, user, provider="midtrans", status="paid", order_id="NAR-X-lookup")
        body = look(client, auth, admin, user.email).json()
        assert set(body) == {"id", "masked_email", "masked_name", "tier", "role", "created_at", "status", "last_action"}
        assert "Judul Rahasia" not in json.dumps(body)

    @pytest.mark.parametrize("partial", ["pengguna", "pengguna.asli@", "asli@example.com", "@example.com", "pengguna.asli@example", ""])
    def test_a_partial_email_finds_nothing(self, client, auth, admin, user, partial):
        res = look(client, auth, admin, partial)
        assert res.status_code in (404, 422)

    def test_an_unknown_email_is_not_found(self, client, auth, admin, user):
        res = look(client, auth, admin, "tidak.ada@example.com")
        assert res.status_code == 404 and res.json()["detail"] == "Akun tidak ditemukan."

    def test_a_deleted_account_is_not_found(self, client, db, auth, admin, user):
        email = user.email
        client.request("DELETE", "/auth/me", json={"password": PASSWORD}, headers=auth(user))
        assert look(client, auth, admin, email).status_code == 404
        assert look(client, auth, admin, f"akun-terhapus-{user.id}@terhapus.invalid").status_code == 404

    def test_a_suspended_account_shows_its_status_and_last_action(self, client, auth, admin, user):
        suspend(client, auth, admin, user)
        body = look(client, auth, admin, user.email).json()
        assert body["status"] == "suspended"
        assert body["last_action"]["action"] == "suspend" and body["last_action"]["reason"] == REASON and body["last_action"]["at"]

    def test_the_last_action_is_the_newest_one(self, client, auth, admin, user):
        suspend(client, auth, admin, user)
        reactivate(client, auth, admin, user, {"reason": "Keliru"})
        body = look(client, auth, admin, user.email).json()
        assert body["status"] == "active" and body["last_action"]["action"] == "reactivate" and body["last_action"]["reason"] == "Keliru"

    def test_an_admin_account_can_be_found_and_shows_its_role(self, client, auth, admin):
        assert look(client, auth, admin, admin.email).json()["role"] == "admin"

    def test_the_expired_plan_shows_as_standard(self, client, db, auth, admin, make_user):
        old = make_user("middle", expires_at=datetime.utcnow() - timedelta(days=1), email="lama@example.com")
        assert look(client, auth, admin, old.email).json()["tier"] == "free"


class TestSuspend:
    def test_the_account_is_switched_off(self, client, db, auth, admin, user):
        res = suspend(client, auth, admin, user)
        assert res.status_code == 200 and res.json() == {"id": user.id, "status": "suspended"}
        assert stored(db, user).is_active is False

    def test_the_old_token_stops_working(self, client, auth, admin, user):
        headers = auth(user)
        assert client.get("/auth/me", headers=headers).status_code == 200
        suspend(client, auth, admin, user)
        assert client.get("/auth/me", headers=headers).status_code == 401

    def test_login_says_the_account_is_suspended(self, client, auth, admin, user):
        suspend(client, auth, admin, user)
        res = login(client, user.email)
        assert res.status_code == 403 and res.json()["detail"] == "Akun ditangguhkan. Hubungi pengelola untuk bantuan."

    def test_a_wrong_password_still_looks_like_any_other_failure(self, client, auth, admin, user):
        suspend(client, auth, admin, user)
        assert login(client, user.email, "bukan-sandiku").status_code == 401

    def test_the_audit_row_records_who_whom_and_why(self, client, db, auth, admin, user):
        suspend(client, auth, admin, user)
        db.expire_all()
        [row] = db.query(models.AdminAction).all()
        assert (row.admin_id, row.user_id, row.action, row.reason) == (admin.id, user.id, "suspend", REASON)
        assert abs((datetime.utcnow() - row.created_at).total_seconds()) < 60

    def test_the_owner_gets_an_email_with_the_reason(self, client, auth, admin, user, outbox):
        suspend(client, auth, admin, user)
        [mail] = outbox
        assert mail["to"] == user.email and mail["subject"] == "Akunmu di NARAtive ditangguhkan"
        assert REASON in mail["body"] and REASON in mail["html"]

    def test_the_reason_is_trimmed(self, client, db, auth, admin, user):
        suspend(client, auth, admin, user, "   " + REASON + "  ")
        assert db.query(models.AdminAction).one().reason == REASON

    @pytest.mark.parametrize("reason,code", [("", 422), ("    ", 422), ("abcd", 422), ("  abcd  ", 422), ("abcde", 200), ("x" * 255, 200), ("x" * 256, 422)])
    def test_the_reason_length_rules(self, client, auth, admin, user, reason, code):
        assert suspend(client, auth, admin, user, reason).status_code == code

    def test_a_missing_reason_is_refused(self, client, auth, admin, user):
        res = client.post(f"/admin/accounts/{user.id}/suspend", json={}, headers=auth(admin))
        assert res.status_code == 422

    def test_a_refused_request_changes_nothing(self, client, db, auth, admin, user, outbox):
        suspend(client, auth, admin, user, "abc")
        assert stored(db, user).is_active is True and db.query(models.AdminAction).count() == 0 and outbox == []

    def test_an_admin_cannot_be_suspended(self, client, db, auth, admin, make_user):
        other = make_user("free")
        other.role = "admin"
        db.commit()
        res = suspend(client, auth, admin, other)
        assert res.status_code == 400 and res.json()["detail"] == "Akun admin tidak bisa ditangguhkan."
        assert stored(db, other).is_active is True

    def test_an_admin_cannot_suspend_themselves(self, client, db, auth, admin):
        assert suspend(client, auth, admin, admin).status_code == 400
        assert stored(db, admin).is_active is True

    def test_suspending_twice_is_a_conflict(self, client, db, auth, admin, user):
        suspend(client, auth, admin, user)
        assert suspend(client, auth, admin, user).status_code == 409
        assert db.query(models.AdminAction).count() == 1

    def test_an_unknown_account_is_not_found(self, client, auth, admin):
        res = client.post("/admin/accounts/99999/suspend", json={"reason": REASON}, headers=auth(admin))
        assert res.status_code == 404

    def test_a_deleted_account_cannot_be_suspended(self, client, db, auth, admin, user):
        client.request("DELETE", "/auth/me", json={"password": PASSWORD}, headers=auth(user))
        assert suspend(client, auth, admin, user).status_code == 404
        assert db.query(models.AdminAction).count() == 0

    def test_the_persons_data_is_untouched(self, client, db, auth, admin, user, make_doc):
        make_doc(user, title="Tetap ada")
        make_tx(db, user, provider="midtrans", status="paid", order_id="NAR-X-keep")
        end = user.tier_expires_at
        suspend(client, auth, admin, user)
        row = stored(db, user)
        assert row.tier == "middle" and row.tier_expires_at == end and row.email == "pengguna.asli@example.com" and row.name == user.name
        assert db.query(models.Document).count() == 1 and db.query(models.Transaction).count() == 1

    def test_other_accounts_are_untouched(self, client, db, auth, admin, user, make_user):
        other = make_user("free")
        suspend(client, auth, admin, user)
        assert stored(db, other).is_active is True
        assert client.get("/auth/me", headers=auth(other)).status_code == 200

    def test_a_suspended_account_cannot_reset_its_password_to_get_back_in(self, client, auth, admin, user, outbox):
        suspend(client, auth, admin, user)
        outbox.clear()
        client.post("/auth/password/forgot", json={"email": user.email})
        assert [m for m in outbox if "kata sandi" in m["subject"].lower()] == []


class TestReactivate:
    def test_the_account_works_again(self, client, db, auth, admin, user):
        suspend(client, auth, admin, user)
        res = reactivate(client, auth, admin, user)
        assert res.status_code == 200 and res.json() == {"id": user.id, "status": "active"}
        assert stored(db, user).is_active is True and login(client, user.email).status_code == 200

    def test_the_paid_plan_is_as_it_was(self, client, db, auth, admin, user):
        end = user.tier_expires_at
        suspend(client, auth, admin, user)
        reactivate(client, auth, admin, user)
        row = stored(db, user)
        assert row.tier == "middle" and row.tier_expires_at == end

    def test_an_active_account_is_a_conflict(self, client, auth, admin, user):
        assert reactivate(client, auth, admin, user).status_code == 409

    def test_an_unknown_account_is_not_found(self, client, auth, admin):
        assert client.post("/admin/accounts/99999/reactivate", json={}, headers=auth(admin)).status_code == 404

    def test_a_deleted_account_cannot_be_reactivated(self, client, db, auth, admin, user):
        client.request("DELETE", "/auth/me", json={"password": PASSWORD}, headers=auth(user))
        assert reactivate(client, auth, admin, user).status_code == 404
        assert stored(db, user).is_active is False

    def test_the_reason_is_optional(self, client, db, auth, admin, user):
        suspend(client, auth, admin, user)
        assert reactivate(client, auth, admin, user, {}).status_code == 200
        assert db.query(models.AdminAction).order_by(models.AdminAction.id.desc()).first().reason == ""

    def test_a_reason_longer_than_255_is_refused(self, client, db, auth, admin, user):
        suspend(client, auth, admin, user)
        assert reactivate(client, auth, admin, user, {"reason": "x" * 256}).status_code == 422
        assert stored(db, user).is_active is False

    def test_the_audit_row_and_the_email(self, client, db, auth, admin, user, outbox):
        suspend(client, auth, admin, user)
        outbox.clear()
        reactivate(client, auth, admin, user, {"reason": "  Sudah dijelaskan  "})
        row = db.query(models.AdminAction).order_by(models.AdminAction.id.desc()).first()
        assert (row.admin_id, row.user_id, row.action, row.reason) == (admin.id, user.id, "reactivate", "Sudah dijelaskan")
        [mail] = outbox
        assert mail["to"] == user.email and mail["subject"] == "Akunmu di NARAtive aktif kembali"


class TestAuditLog:
    def entries(self, client, auth, admin, **params):
        res = client.get(AUDIT, params=params, headers=auth(admin))
        assert res.status_code == 200, res.text
        return res.json()

    def test_it_is_empty_at_first(self, client, auth, admin):
        assert self.entries(client, auth, admin) == []

    def test_newest_first_with_the_admin_and_a_masked_target(self, client, auth, admin, user):
        suspend(client, auth, admin, user)
        reactivate(client, auth, admin, user, {"reason": "Keliru"})
        first, second = self.entries(client, auth, admin)
        assert (first["action"], first["reason"]) == ("reactivate", "Keliru")
        assert (second["action"], second["reason"]) == ("suspend", REASON)
        assert first["admin_name"] == admin.name and first["masked_email"] == "p***i@e***.com" and first["at"]
        assert set(first) == {"action", "reason", "at", "admin_name", "masked_email"}

    def test_the_full_email_never_appears(self, client, auth, admin, user):
        suspend(client, auth, admin, user)
        assert "pengguna.asli" not in client.get(AUDIT, headers=auth(admin)).text

    def test_the_limit_is_respected_and_bounded(self, client, db, auth, admin, make_user):
        for i in range(5):
            target = make_user("free", email=f"orang{i}@example.com")
            suspend(client, auth, admin, target)
        assert len(self.entries(client, auth, admin, limit=3)) == 3
        assert len(self.entries(client, auth, admin)) == 5
        assert client.get(AUDIT, params={"limit": 0}, headers=auth(admin)).status_code == 422
        assert client.get(AUDIT, params={"limit": 101}, headers=auth(admin)).status_code == 422

    def test_the_default_limit_is_twenty(self, client, db, auth, admin, make_user):
        for i in range(22):
            db.add(models.AdminAction(admin_id=admin.id, user_id=None, action="suspend", reason="x" * 5))
        db.commit()
        assert len(self.entries(client, auth, admin)) == 20

    def test_a_row_whose_account_is_gone_still_lists(self, client, db, auth, admin):
        db.add(models.AdminAction(admin_id=None, user_id=None, action="suspend", reason="alasan lama"))
        db.commit()
        [row] = self.entries(client, auth, admin)
        assert row["admin_name"] == "" and row["masked_email"] == ""

    def test_the_log_survives_the_target_deleting_their_account(self, client, db, auth, admin, user):
        suspend(client, auth, admin, user)
        reactivate(client, auth, admin, user)
        client.request("DELETE", "/auth/me", json={"password": PASSWORD}, headers=auth(user))
        assert len(self.entries(client, auth, admin)) == 2
        assert not models.AdminAction.__table__.foreign_keys


class TestTheNumbers:
    def test_a_suspended_account_counts_as_inactive(self, client, auth, admin, user):
        suspend(client, auth, admin, user)
        users = client.get(URL, headers=auth(admin)).json()["users"]
        assert users["total"] == 1 and users["inactive"] == 1 and users["deleted"] == 0
        assert users["per_tier"]["middle"] == 0

    def test_reactivating_restores_the_counts(self, client, auth, admin, user):
        suspend(client, auth, admin, user)
        reactivate(client, auth, admin, user)
        users = client.get(URL, headers=auth(admin)).json()["users"]
        assert users["inactive"] == 0 and users["per_tier"]["middle"] == 1

    def test_the_overview_stays_free_of_identity(self, client, auth, admin, user):
        suspend(client, auth, admin, user)
        assert "pengguna.asli" not in client.get(URL, headers=auth(admin)).text
