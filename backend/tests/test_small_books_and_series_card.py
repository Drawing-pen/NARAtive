from datetime import datetime, timedelta

import pytest

from app.db import models
from app.ml.analyzer import explain, rate, summarize
from app.services import rating as rating_service
from tests.test_whole_book import LOCKED, P, S, V, Z, book, series

CLEAN = {"profanity": 0.0, "sexual": 0.0, "violence": 0.0}
SEX = {"profanity": 0.0, "sexual": 0.9, "violence": 0.0}
VIO = {"profanity": 0.0, "sexual": 0.0, "violence": 0.95}


class TestRateWithTotal:
    def test_one_sexual_paragraph_in_a_one_paragraph_book_is_mature(self):
        assert rate({"sexual": 100.0, "violence": 0.0}, {"sexual": 1, "violence": 0}, total=1) == "Mature"

    def test_two_of_two_is_still_not_explicit(self):
        assert rate({"sexual": 100.0, "violence": 0.0}, {"sexual": 2, "violence": 0}, total=2) == "Mature"

    def test_three_of_three_is_explicit(self):
        assert rate({"sexual": 100.0, "violence": 0.0}, {"sexual": 3, "violence": 0}, total=3) == "Explicit"

    def test_one_violent_paragraph_in_a_tiny_book_is_mature(self):
        assert rate({"sexual": 0.0, "violence": 100.0}, {"sexual": 0, "violence": 1}, total=1) == "Mature"

    def test_a_clean_tiny_book_stays_general(self):
        assert rate({"sexual": 0.0, "violence": 0.0}, {"sexual": 0, "violence": 0}, total=1) == "General"

    def test_a_big_book_keeps_the_original_paragraph_minimums(self):
        assert rate({"sexual": 1.0, "violence": 0.0}, {"sexual": 1, "violence": 0}, total=100) == "General"
        assert rate({"sexual": 2.0, "violence": 0.0}, {"sexual": 2, "violence": 0}, total=100) == "Mature"

    def test_callers_without_a_total_behave_as_before(self):
        assert rate({"sexual": 100.0, "violence": 0.0}, {"sexual": 1, "violence": 0}) == "General"

    def test_the_reasons_still_explain_a_tiny_book_rating(self):
        pct, hits = {"sexual": 100.0, "violence": 0.0, "profanity": 0.0}, {"sexual": 1, "violence": 0, "profanity": 0}
        reasons = explain(pct, hits, total=1)
        assert reasons and "Mature" in reasons[0]


class TestSummarizeTinyBooks:
    def test_a_single_sexual_paragraph_rates_mature(self):
        assert summarize([SEX])["rating"] == "Mature"

    def test_two_sexual_paragraphs_rate_mature(self):
        assert summarize([SEX, SEX])["rating"] == "Mature"

    def test_three_sexual_paragraphs_rate_explicit(self):
        assert summarize([SEX, SEX, SEX])["rating"] == "Explicit"

    def test_a_single_clean_paragraph_is_general(self):
        assert summarize([CLEAN])["rating"] == "General"

    def test_one_flagged_paragraph_among_a_hundred_stays_general(self):
        assert summarize([SEX] + [CLEAN] * 99)["rating"] == "General"


class TestBreakdownOfATinyDocument:
    def test_the_document_breakdown_uses_the_tiny_book_rule(self, db, make_user):
        owner = make_user("middle", expires_at=datetime.utcnow() + timedelta(days=5))
        doc = book(db, owner, "Pendek", [S])
        out = rating_service.breakdown(db, doc)
        assert out["rating"] == "Mature" and out["reasons"]


@pytest.fixture
def owner(make_user):
    return make_user("high", expires_at=datetime.utcnow() + timedelta(days=20))


def listing(client, auth, user):
    res = client.get("/collections", headers=auth(user))
    assert res.status_code == 200
    return res.json()


class TestSeriesCardRating:
    def test_a_high_account_sees_the_combined_rating_on_the_series(self, client, db, auth, owner):
        sid = series(client, auth, owner, [book(db, owner, "A", [S]), book(db, owner, "B", [S])])
        item = next(c for c in listing(client, auth, owner) if c["id"] == sid)
        assert item["rating"] == "Mature" and item["age_range"] == "17+"

    def test_the_creation_response_also_carries_it(self, client, db, auth, owner):
        docs = [book(db, owner, "A", [S]), book(db, owner, "B", [S])]
        res = client.post("/collections", json={"name": "Baru", "document_ids": [d.id for d in docs]}, headers=auth(owner))
        assert res.json()["rating"] == "Mature"

    def test_a_series_with_an_unfinished_part_has_no_rating_yet(self, client, db, auth, owner):
        sid = series(client, auth, owner, [book(db, owner, "A", [S]), book(db, owner, "B", [Z], status="analyzing")])
        item = next(c for c in listing(client, auth, owner) if c["id"] == sid)
        assert item["rating"] is None and item["age_range"] is None

    @pytest.mark.parametrize("tier", ["free", "middle"])
    def test_lower_plans_get_no_combined_rating(self, client, db, auth, make_user, tier):
        user = make_user(tier, expires_at=datetime.utcnow() + timedelta(days=5) if tier != "free" else None)
        sid = series(client, auth, user, [book(db, user, "A", [S]), book(db, user, "B", [Z])])
        item = next(c for c in listing(client, auth, user) if c["id"] == sid)
        assert item["rating"] is None and item["age_range"] is None


def export(client, auth, user, sid):
    return client.get(f"/collections/{sid}/whole/export", headers=auth(user))


class TestWholeExport:
    def test_login_is_required(self, client):
        assert client.get("/collections/1/whole/export").status_code == 401

    @pytest.mark.parametrize("tier", ["free", "middle"])
    def test_lower_plans_are_locked(self, client, db, auth, make_user, tier):
        user = make_user(tier, expires_at=datetime.utcnow() + timedelta(days=5) if tier != "free" else None)
        sid = series(client, auth, user, [book(db, user, "A", [Z]), book(db, user, "B", [Z])])
        res = export(client, auth, user, sid)
        assert res.status_code == 403 and res.json()["detail"] == LOCKED

    def test_someone_elses_series_is_not_found(self, client, db, auth, owner, make_user):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z]), book(db, owner, "B", [Z])])
        other = make_user("high", expires_at=datetime.utcnow() + timedelta(days=5))
        assert export(client, auth, other, sid).status_code == 404

    def test_an_unfinished_part_blocks_the_export(self, client, db, auth, owner):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z]), book(db, owner, "Belum", [Z], status="analyzing")])
        res = export(client, auth, owner, sid)
        assert res.status_code == 409 and "Belum selesai: Belum" in res.json()["detail"]

    def test_the_export_is_one_pdf_with_all_parts_in_order(self, client, db, auth, owner):
        import pymupdf

        sid = series(client, auth, owner, [book(db, owner, "Buku Satu", [S, S]), book(db, owner, "Buku Dua", [Z, V])], name="Seri Naga")
        res = export(client, auth, owner, sid)
        assert res.status_code == 200 and res.headers["content-type"] == "application/pdf"
        assert res.content.startswith(b"%PDF")
        text = "".join(page.get_text() for page in pymupdf.open("pdf", res.content))
        assert "Seri Naga" in text and "Mature" in text
        assert text.index("Buku Satu") < text.index("Buku Dua")
        assert "Paragraf 0" in text and "Paragraf 1" in text

    def test_the_file_name_is_cleaned(self, client, db, auth, owner):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z]), book(db, owner, "B", [Z])], name='Seri: "Naga"/1')
        res = export(client, auth, owner, sid)
        assert 'filename="NARAtive - Seri_ _Naga__1.pdf"' in res.headers["content-disposition"]

    def test_flagged_paragraphs_are_highlighted_and_labelled(self, client, db, auth, owner):
        import pymupdf

        sid = series(client, auth, owner, [book(db, owner, "A", [S]), book(db, owner, "B", [Z])])
        text = "".join(page.get_text() for page in pymupdf.open("pdf", export(client, auth, owner, sid).content))
        assert "Seksual" in text

    def test_the_combined_summary_is_included_when_it_exists(self, client, db, auth, owner):
        import pymupdf

        sid = series(client, auth, owner, [book(db, owner, "A", [Z]), book(db, owner, "B", [Z])])
        col = db.get(models.Collection, sid)
        col.summary, col.summary_status = "Ringkasan seluruh seri naga.", "done"
        db.commit()
        text = "".join(page.get_text() for page in pymupdf.open("pdf", export(client, auth, owner, sid).content))
        assert "Rangkuman cerita" in text and "Ringkasan seluruh seri naga" in text
