from datetime import datetime, timedelta

import pytest

from tests.test_admin import URL, admin, tx  # noqa: F401


def get(client, auth, admin, **params):
    return client.get(URL, params=params, headers=auth(admin))


def body(client, auth, admin, **params):
    res = get(client, auth, admin, **params)
    assert res.status_code == 200, res.text
    return res.json()


@pytest.fixture
def world(db, admin, make_user, make_doc):
    buyer = make_user("middle", expires_at=datetime.utcnow() + timedelta(days=10))
    make_doc(buyer)
    tx(db, buyer, amount=29_000)
    make_doc(admin, title="Milik admin 1")
    make_doc(admin, title="Milik admin 2", status="not_novel")
    tx(db, admin, amount=59_000, plan="high")
    tx(db, admin, status="pending", amount=5_000, kind="pay_per_check", plan=None)
    return buyer


class TestDefault:
    def test_admin_data_is_excluded_by_default(self, client, auth, admin, world):
        data = body(client, auth, admin)
        assert data["users"]["total"] == 1
        assert data["documents"]["total"] == 1
        assert data["revenue"]["paid_total"] == 29_000
        assert data["revenue"]["by_status"]["pending"] == 0

    def test_false_behaves_like_no_parameter(self, client, auth, admin, world):
        default, explicit = body(client, auth, admin), body(client, auth, admin, include_admin="false")
        for section in ("users", "documents", "revenue", "quota"):
            assert default[section] == explicit[section]

    def test_an_invalid_value_is_refused(self, client, auth, admin, world):
        assert get(client, auth, admin, include_admin="mungkin").status_code == 422


class TestIncluded:
    def test_accounts_documents_and_payments_of_admins_are_counted(self, client, auth, admin, world):
        data = body(client, auth, admin, include_admin="true")
        assert data["users"]["total"] == 2
        assert data["documents"]["total"] == 3
        assert data["documents"]["by_status"]["not_novel"] == 1
        assert data["documents"]["by_status"]["done"] == 2
        assert data["revenue"]["paid_total"] == 29_000 + 59_000
        assert data["revenue"]["by_status"]["pending"] == 1
        assert data["revenue"]["by_status"]["paid"] == 2

    def test_by_plan_counts_the_admin_purchase_too(self, client, auth, admin, world):
        plans = body(client, auth, admin, include_admin="true")["revenue"]["by_plan"]
        assert plans["middle"] == {"count": 1, "amount": 29_000}
        assert plans["high"] == {"count": 1, "amount": 59_000}

    def test_upload_and_signup_series_include_admin_activity(self, client, auth, admin, world):
        off = body(client, auth, admin)
        on = body(client, auth, admin, include_admin="true")
        assert sum(p["count"] for p in off["documents"]["uploads"]) == 1
        assert sum(p["count"] for p in on["documents"]["uploads"]) == 3
        assert sum(p["count"] for p in on["users"]["signups"]) == sum(p["count"] for p in off["users"]["signups"]) + 1

    def test_the_period_filter_still_applies(self, client, auth, admin, world):
        year = datetime.utcnow().year
        on = body(client, auth, admin, include_admin="true", year=year)
        assert on["documents"]["total"] == 3
        other = body(client, auth, admin, include_admin="true", year=year - 1)
        assert other["documents"]["total"] == 0

    def test_an_overdue_pending_order_of_an_admin_counts_as_needing_a_check(self, client, auth, admin, db, world):
        from app.db import models

        row = db.query(models.Transaction).filter(models.Transaction.status == "pending").one()
        row.expires_at = datetime.utcnow() - timedelta(hours=1)
        db.commit()
        assert body(client, auth, admin)["revenue"]["needs_check"] == 0
        assert body(client, auth, admin, include_admin="true")["revenue"]["needs_check"] == 1

    def test_deleted_admin_accounts_are_counted_as_deleted_only_when_included(self, client, auth, admin, db, make_user):
        gone = make_user()
        gone.role = "admin"
        gone.deleted_at = datetime.utcnow()
        db.commit()
        assert body(client, auth, admin)["users"]["deleted"] == 0
        assert body(client, auth, admin, include_admin="true")["users"]["deleted"] == 1


class TestPaymentListUnchanged:
    def test_the_order_list_already_includes_every_account(self, client, auth, admin, world):
        res = client.get("/admin/payments", headers=auth(admin))
        assert res.status_code == 200 and res.json()["total"] == 3

    def test_include_admin_makes_the_summary_match_the_list(self, client, auth, admin, world):
        listed = client.get("/admin/payments", headers=auth(admin)).json()["total"]
        data = body(client, auth, admin, include_admin="true")
        assert sum(data["revenue"]["by_status"].values()) == listed
