import pytest

from app.api.routers import documents
from app.core.plans import LIMITS
from app.db import models
from app.services import billing, doc_type
from tests.builders import make_epub, prose


@pytest.fixture
def user(make_user):
    return make_user("free")


def consume(db, user):
    source = billing.consume_analysis(db, user)
    db.commit()
    return source


def doc(db, user, status, source=None):
    row = models.Document(
        user_id=user.id, title=f"Buku {status}", filename="b.epub", page_count=5, paragraph_count=1, status=status, quota_source=source,
    )
    db.add(row)
    db.commit()
    return row


def used(db, user):
    db.expire_all()
    return billing.used_this_month(db, user)


def delete(client, auth, user, row):
    return client.delete(f"/documents/{row.id}", headers=auth(user))


class TestConsumeAndRefund:
    def test_the_monthly_quota_is_used_first_and_reported(self, db, user):
        assert consume(db, user) == "monthly"
        db.commit()
        assert billing.used_this_month(db, user) == 1

    def test_extra_analyses_are_used_once_the_month_is_full_and_reported(self, db, make_user):
        buyer = make_user("free", extra_checks=2)
        for _ in range(LIMITS["free"].monthly):
            consume(db, buyer)
        assert consume(db, buyer) == "extra"
        assert buyer.extra_checks == 1

    def test_refunding_the_monthly_quota_gives_it_back(self, db, user):
        consume(db, user)
        db.commit()
        assert billing.refund_analysis(db, user, "monthly") is True
        db.commit()
        assert billing.used_this_month(db, user) == 0

    def test_refunding_an_extra_analysis_gives_it_back(self, db, make_user):
        buyer = make_user("free", extra_checks=1)
        assert billing.refund_analysis(db, buyer, "extra") is True
        assert buyer.extra_checks == 2

    def test_nothing_is_refunded_without_a_source(self, db, user):
        assert billing.refund_analysis(db, user, None) is False

    def test_the_monthly_counter_never_goes_below_zero(self, db, user):
        assert billing.refund_analysis(db, user, "monthly") is False
        assert billing.used_this_month(db, user) == 0

    def test_a_refund_of_an_unknown_source_does_nothing(self, db, user):
        assert billing.refund_analysis(db, user, "lain") is False


class TestCancellingAnAnalysis:
    @pytest.mark.parametrize("status", ["queued", "analyzing"])
    def test_cancelling_before_it_finishes_returns_the_monthly_quota(self, client, db, auth, user, status):
        consume(db, user)
        db.commit()
        row = doc(db, user, status, "monthly")
        assert used(db, user) == 1
        assert delete(client, auth, user, row).status_code == 204
        assert used(db, user) == 0

    def test_cancelling_returns_an_extra_analysis_when_that_is_what_was_used(self, client, db, auth, make_user):
        buyer = make_user("free", extra_checks=0)
        row = doc(db, buyer, "analyzing", "extra")
        assert delete(client, auth, buyer, row).status_code == 204
        db.expire_all()
        assert db.get(models.User, buyer.id).extra_checks == 1

    def test_cancelling_while_still_reading_costs_and_returns_nothing(self, client, db, auth, user):
        row = doc(db, user, "reading")
        assert delete(client, auth, user, row).status_code == 204
        assert used(db, user) == 0

    @pytest.mark.parametrize("status", ["done", "failed", "not_novel"])
    def test_deleting_a_finished_book_does_not_return_quota(self, client, db, auth, user, status):
        consume(db, user)
        db.commit()
        row = doc(db, user, status, "monthly")
        assert delete(client, auth, user, row).status_code == 204
        assert used(db, user) == 1

    def test_a_book_without_a_recorded_source_returns_nothing(self, client, db, auth, user):
        consume(db, user)
        db.commit()
        row = doc(db, user, "queued", None)
        delete(client, auth, user, row)
        assert used(db, user) == 1

    def test_cancelling_twice_returns_the_quota_only_once(self, client, db, auth, user):
        consume(db, user)
        consume(db, user)
        db.commit()
        row = doc(db, user, "queued", "monthly")
        delete(client, auth, user, row)
        assert delete(client, auth, user, row).status_code == 404
        assert used(db, user) == 1

    def test_someone_elses_book_cannot_be_cancelled(self, client, db, auth, user, make_user):
        consume(db, user)
        db.commit()
        row = doc(db, user, "queued", "monthly")
        assert delete(client, auth, make_user("free"), row).status_code == 404
        assert used(db, user) == 1

    def test_the_freed_quota_lets_the_user_upload_again(self, db, user):
        for _ in range(LIMITS["free"].monthly):
            consume(db, user)
        db.commit()
        assert billing.remaining_analyses(db, user) == 0
        billing.refund_analysis(db, user, "monthly")
        db.commit()
        assert billing.remaining_analyses(db, user) == 1


class TestTheSourceIsRecorded:
    @pytest.fixture(autouse=True)
    def environment(self, monkeypatch):
        monkeypatch.setattr(documents, "analysis_ready", lambda: True)
        monkeypatch.setattr(documents, "enqueue", lambda doc_id: None)

    def upload(self, client, auth, user, verdict, monkeypatch):
        monkeypatch.setattr(doc_type, "classify", lambda texts, timeout=None: verdict)
        epub = make_epub([("a.xhtml", f"<h1>Bab</h1><p>{prose(4)}</p>")])
        return client.post("/documents", files={"file": ("Buku.epub", epub, "application/epub+zip")}, headers=auth(user))

    def test_an_epub_novel_records_where_its_quota_came_from(self, client, db, auth, user, monkeypatch):
        res = self.upload(client, auth, user, "novel", monkeypatch)
        assert res.status_code == 201
        assert db.get(models.Document, res.json()["id"]).quota_source == "monthly"

    def test_an_epub_that_is_not_a_novel_records_nothing_and_uses_nothing(self, client, db, auth, user, monkeypatch):
        res = self.upload(client, auth, user, "other", monkeypatch)
        assert res.json()["status"] == "not_novel"
        assert db.get(models.Document, res.json()["id"]).quota_source is None
        assert used(db, user) == 0

    def test_a_non_novel_never_uses_an_extra_analysis_either(self, client, db, auth, make_user, monkeypatch):
        buyer = make_user("free", extra_checks=3)
        for _ in range(LIMITS["free"].monthly):
            consume(db, buyer)
        db.commit()
        buyer.extra_checks = 3
        db.commit()
        self.upload(client, auth, buyer, "other", monkeypatch)
        db.expire_all()
        assert db.get(models.User, buyer.id).extra_checks == 3
        assert billing.used_this_month(db, buyer) == LIMITS["free"].monthly

    def test_a_non_novel_pdf_uses_no_quota_in_any_plan(self, client, db, auth, make_user, monkeypatch):
        from app.services import reader_jobs
        from tests.builders import make_pdf

        monkeypatch.setattr(reader_jobs, "enqueue_read", lambda doc_id: None)
        monkeypatch.setattr(reader_jobs.jobs, "enqueue", lambda doc_id: None)
        monkeypatch.setattr(doc_type, "classify", lambda texts, timeout=None: "other")
        for tier in ("free", "middle", "high"):
            from datetime import datetime, timedelta

            owner = make_user(tier, expires_at=datetime.utcnow() + timedelta(days=5) if tier != "free" else None)
            pages = [f"Bab {n}\n\n{prose(3, n)}" for n in range(1, 4)]
            res = client.post("/documents", files={"file": ("Artikel.pdf", make_pdf(pages), "application/pdf")}, headers=auth(owner))
            assert res.status_code == 201
            reader_jobs.process_read(res.json()["id"])
            db.expire_all()
            row = db.get(models.Document, res.json()["id"])
            assert row.status == "not_novel" and row.quota_source is None
            assert billing.used_this_month(db, owner) == 0
