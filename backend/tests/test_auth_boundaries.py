from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import settings
from app.core.security import ALGORITHM
from app.db import models

PASSWORD = "sandi-uji-123"


def register(client, **overrides):
    body = {"name": "Rana", "email": "rana@example.com", "password": "kata-sandi-aman", **overrides}
    return client.post("/auth/register", json=body)


def login(client, email, password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def token(sub="1", minutes=60, key=None):
    exp = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    payload = {"exp": exp} if sub is None else {"sub": sub, "exp": exp}
    return jwt.encode(payload, key or settings.secret_key, algorithm=ALGORITHM)


def me(client, bearer):
    return client.get("/auth/me", headers={"Authorization": f"Bearer {bearer}"})


class TestRegistrationBoundaries:
    @pytest.mark.parametrize("name", ["R", "x" * 49, "x" * 50])
    def test_names_of_one_to_fifty_characters_are_accepted(self, client, outbox, name):
        assert register(client, name=name).status_code == 202

    @pytest.mark.parametrize("name", ["", "   ", "\t\n", "x" * 51, "x" * 500])
    def test_empty_or_too_long_names_are_refused(self, client, outbox, name):
        assert register(client, name=name).status_code == 422 and outbox == []

    @pytest.mark.parametrize("password", ["1234567", "x" * 7, ""])
    def test_passwords_shorter_than_eight_are_refused(self, client, outbox, password):
        assert register(client, password=password).status_code == 422 and outbox == []

    @pytest.mark.parametrize("password", ["x" * 8, "x" * 9, "x" * 71, "x" * 72, "é" * 36])
    def test_passwords_of_eight_to_seventy_two_bytes_are_accepted(self, client, outbox, password):
        assert register(client, password=password).status_code == 202

    @pytest.mark.parametrize("password", ["x" * 73, "é" * 37, "x" * 200])
    def test_passwords_over_seventy_two_bytes_are_refused(self, client, outbox, password):
        assert register(client, password=password).status_code == 422 and outbox == []

    @pytest.mark.parametrize("email", ["bukan-email", "a@", "@b.com", "a b@c.com", "a@b", "", "a@@b.com"])
    def test_badly_formed_emails_are_refused(self, client, outbox, email):
        assert register(client, email=email).status_code == 422 and outbox == []

    def test_missing_fields_are_refused(self, client, outbox):
        for field in ("name", "email", "password"):
            body = {"name": "Rana", "email": "rana@example.com", "password": "kata-sandi-aman"}
            body.pop(field)
            assert client.post("/auth/register", json=body).status_code == 422
        assert outbox == []

    def test_the_email_is_stored_in_lowercase(self, client, db, outbox):
        register(client, email="Rana.Besar@Example.COM")
        assert db.query(models.EmailVerification).one().email == "rana.besar@example.com"

    def test_a_role_sent_in_the_request_is_ignored(self, client, outbox):
        assert register(client, role="admin", tier="high").status_code == 202


class TestLoginFailures:
    def test_a_wrong_password_gives_the_generic_message(self, client, make_user):
        user = make_user("free")
        res = login(client, user.email, "bukan-sandiku")
        assert res.status_code == 401 and res.json()["detail"] == "Email atau kata sandi salah."

    def test_an_unknown_email_gives_the_same_message(self, client):
        res = login(client, "tidak.ada@example.com")
        assert res.status_code == 401 and res.json()["detail"] == "Email atau kata sandi salah."

    def test_the_email_may_be_typed_in_capitals(self, client, make_user):
        user = make_user("free")
        assert login(client, user.email.upper()).status_code == 200

    def test_an_inactive_account_with_the_right_password_is_forbidden(self, client, db, make_user):
        user = make_user("free")
        user.is_active = False
        db.commit()
        res = login(client, user.email)
        assert res.status_code == 403 and "ditangguhkan" in res.json()["detail"]

    def test_empty_fields_are_refused(self, client):
        assert client.post("/auth/login", json={"email": "", "password": ""}).status_code == 422
        assert client.post("/auth/login", json={}).status_code == 422

    def test_the_answer_carries_a_working_token_and_the_user(self, client, make_user):
        user = make_user("middle", expires_at=datetime.utcnow() + timedelta(days=5))
        body = login(client, user.email).json()
        assert body["token_type"] == "bearer" and body["user"]["tier"] == "middle" and body["user"]["role"] == "user"
        assert me(client, body["access_token"]).status_code == 200


class TestTokens:
    def test_a_missing_token_is_refused(self, client):
        res = client.get("/auth/me")
        assert res.status_code == 401 and res.json()["detail"] == "Silakan masuk terlebih dahulu."

    def test_an_expired_token_asks_to_sign_in_again(self, client, make_user):
        user = make_user("free")
        res = me(client, token(sub=str(user.id), minutes=-1))
        assert res.status_code == 401 and res.json()["detail"] == "Sesi berakhir. Silakan masuk lagi."

    @pytest.mark.parametrize("bad", ["bukan-token", "a.b.c", ""])
    def test_a_malformed_token_is_invalid(self, client, bad):
        res = me(client, bad)
        assert res.status_code == 401 and res.json()["detail"] in ("Sesi tidak valid. Silakan masuk lagi.", "Silakan masuk terlebih dahulu.")

    def test_a_token_signed_with_another_key_is_invalid(self, client, make_user):
        user = make_user("free")
        res = me(client, token(sub=str(user.id), key="kunci-lain-yang-cukup-panjang-aaaaaaaaaaaa"))
        assert res.status_code == 401 and res.json()["detail"] == "Sesi tidak valid. Silakan masuk lagi."

    @pytest.mark.parametrize("sub", [None, "abc", ""])
    def test_a_token_without_a_usable_subject_is_invalid(self, client, sub):
        res = me(client, token(sub=sub))
        assert res.status_code == 401 and res.json()["detail"] == "Sesi tidak valid. Silakan masuk lagi."

    def test_a_token_for_a_user_that_does_not_exist_is_refused(self, client):
        res = me(client, token(sub="99999"))
        assert res.status_code == 401 and res.json()["detail"] == "Akun tidak ditemukan atau tidak aktif."

    def test_a_token_of_an_inactive_account_is_refused(self, client, db, make_user):
        user = make_user("free")
        good = token(sub=str(user.id))
        user.is_active = False
        db.commit()
        assert me(client, good).status_code == 401

    def test_a_valid_token_works(self, client, make_user):
        user = make_user("free")
        res = me(client, token(sub=str(user.id)))
        assert res.status_code == 200 and res.json()["email"] == user.email

    def test_the_wrong_scheme_is_refused(self, client, make_user):
        user = make_user("free")
        res = client.get("/auth/me", headers={"Authorization": f"Basic {token(sub=str(user.id))}"})
        assert res.status_code == 401
