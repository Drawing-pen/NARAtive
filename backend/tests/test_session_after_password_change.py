from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import settings
from app.core.security import ALGORITHM, create_access_token
from tests.test_password_reset import code_from, forgot, reset

PASSWORD = "sandi-uji-123"
NEW_PASSWORD = "sandi-baru-456"
LOCKED = "Kata sandi akun diganti. Silakan masuk lagi."


@pytest.fixture
def user(make_user):
    return make_user(email="rana@example.com")


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def token_at(user, issued, with_iat=True):
    payload = {"sub": str(user.id), "exp": datetime.now(timezone.utc) + timedelta(hours=1)}
    if with_iat:
        payload["iat"] = int(issued.timestamp())
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def change(client, token, current=PASSWORD, new=NEW_PASSWORD):
    return client.put("/auth/me/password", json={"current_password": current, "new_password": new}, headers=bearer(token))


def me(client, token):
    return client.get("/auth/me", headers=bearer(token))


class TestTokens:
    def test_a_new_token_carries_the_time_it_was_issued(self, user):
        payload = jwt.decode(create_access_token(user.id), settings.secret_key, algorithms=[ALGORITHM])
        assert abs(payload["iat"] - int(datetime.now(timezone.utc).timestamp())) <= 2


class TestChangingThePassword:
    def test_nothing_changes_for_an_account_that_never_changed_its_password(self, client, user):
        old = token_at(user, datetime.now(timezone.utc) - timedelta(days=3))
        assert me(client, old).status_code == 200

    def test_the_other_device_is_signed_out_on_its_next_request(self, client, user):
        phone = token_at(user, datetime.now(timezone.utc) - timedelta(minutes=10))
        laptop = create_access_token(user.id)
        assert change(client, laptop).status_code == 200
        res = me(client, phone)
        assert res.status_code == 401 and res.json()["detail"] == LOCKED

    def test_the_device_that_changed_it_stays_signed_in_with_the_new_token(self, client, user):
        laptop = create_access_token(user.id)
        new_token = change(client, laptop).json()["access_token"]
        assert me(client, new_token).status_code == 200

    def test_logging_in_again_gives_a_working_token(self, client, user):
        change(client, create_access_token(user.id))
        token = client.post("/auth/login", json={"email": user.email, "password": NEW_PASSWORD}).json()["access_token"]
        assert me(client, token).status_code == 200

    def test_a_token_without_an_issue_time_is_refused_once_the_password_changed(self, client, user):
        legacy = token_at(user, datetime.now(timezone.utc), with_iat=False)
        assert me(client, legacy).status_code == 200
        change(client, create_access_token(user.id))
        assert me(client, legacy).status_code == 401

    def test_a_failed_change_does_not_sign_anyone_out(self, client, user):
        phone = token_at(user, datetime.now(timezone.utc) - timedelta(minutes=10))
        assert change(client, create_access_token(user.id), current="salah-sandi").status_code == 400
        assert me(client, phone).status_code == 200

    def test_other_accounts_are_not_affected(self, client, user, make_user):
        other = make_user()
        token = token_at(other, datetime.now(timezone.utc) - timedelta(minutes=10))
        change(client, create_access_token(user.id))
        assert me(client, token).status_code == 200

    def test_every_endpoint_applies_the_rule(self, client, user):
        phone = token_at(user, datetime.now(timezone.utc) - timedelta(minutes=10))
        change(client, create_access_token(user.id))
        for url in ("/documents", "/billing/overview", "/collections"):
            assert client.get(url, headers=bearer(phone)).status_code == 401


class TestTheBoundary:
    def test_a_token_issued_in_the_same_second_as_the_change_is_accepted(self, client, db, user):
        moment = datetime.utcnow().replace(microsecond=0)
        user.password_changed_at = moment
        db.commit()
        assert me(client, token_at(user, moment.replace(tzinfo=timezone.utc))).status_code == 200

    def test_a_token_issued_one_second_before_is_refused(self, client, db, user):
        moment = datetime.utcnow().replace(microsecond=0)
        user.password_changed_at = moment
        db.commit()
        assert me(client, token_at(user, moment.replace(tzinfo=timezone.utc) - timedelta(seconds=1))).status_code == 401

    def test_the_change_time_is_stored(self, client, db, user):
        before = datetime.utcnow() - timedelta(seconds=2)
        change(client, create_access_token(user.id))
        db.refresh(user)
        assert user.password_changed_at is not None and user.password_changed_at >= before


class TestResettingForgottenPassword:
    def test_a_reset_signs_out_every_old_session(self, client, db, user, outbox):
        old = token_at(user, datetime.now(timezone.utc) - timedelta(minutes=10))
        forgot(client)
        res = reset(client, code_from(outbox[0]))
        assert res.status_code == 200
        assert me(client, old).status_code == 401
        assert me(client, res.json()["access_token"]).status_code == 200
        db.refresh(user)
        assert user.password_changed_at is not None

    def test_the_reset_token_signs_the_user_in(self, client, user, outbox):
        forgot(client)
        token = reset(client, code_from(outbox[0])).json()["access_token"]
        assert me(client, token).json()["email"] == "rana@example.com"
