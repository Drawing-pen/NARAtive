from datetime import datetime, timedelta

import pytest

from app.db import models
from app.services import summarizer

Z = (0.0, 0.0, 0.0)
S = (0.0, 0.9, 0.0)
V = (0.0, 0.0, 0.9)
P = (0.9, 0.0, 0.0)

LOCKED = "Fitur ini khusus pengguna High Tier."


def book(db, owner, title, scores, status="done", pages=10, chapters=1, heaviness=None, rating="General", adult=0.0):
    doc = models.Document(
        user_id=owner.id, title=title, filename=f"{title}.epub", page_count=pages, paragraph_count=len(scores), status=status,
        rating=rating, pct_sexual=0.0, pct_violence=0.0, pct_profanity=0.0, pct_adult=adult, heaviness=heaviness,
        analyzed_at=datetime.utcnow() if status == "done" else None,
    )
    doc.chapters = [models.Chapter(number=n + 1, title=f"Bab {n + 1}") for n in range(chapters)]
    doc.paragraphs = [
        models.Paragraph(idx=i, chapter_no=1, text=f"Paragraf {i}", profanity=p, sexual=s, violence=v) for i, (p, s, v) in enumerate(scores)
    ]
    db.add(doc)
    db.commit()
    return doc


def series(client, auth, owner, docs, name="Seri Uji"):
    res = client.post("/collections", json={"name": name, "document_ids": [d.id for d in docs]}, headers=auth(owner))
    assert res.status_code == 201, res.text
    return res.json()["id"]


def whole(client, auth, user, series_id):
    return client.get(f"/collections/{series_id}/whole", headers=auth(user))


@pytest.fixture
def owner(make_user):
    return make_user("high", expires_at=datetime.utcnow() + timedelta(days=20))


class TestAccess:
    def test_login_is_required(self, client):
        assert client.get("/collections/1/whole").status_code == 401

    @pytest.mark.parametrize("tier", ["free", "middle"])
    def test_lower_plans_are_locked(self, client, db, auth, make_user, tier):
        user = make_user(tier, expires_at=datetime.utcnow() + timedelta(days=5) if tier != "free" else None)
        sid = series(client, auth, user, [book(db, user, "A", [Z]), book(db, user, "B", [Z])])
        res = whole(client, auth, user, sid)
        assert res.status_code == 403 and res.json()["detail"] == LOCKED

    def test_an_expired_high_plan_is_locked(self, client, db, auth, make_user):
        user = make_user("high", expires_at=datetime.utcnow() + timedelta(days=5))
        sid = series(client, auth, user, [book(db, user, "A", [Z]), book(db, user, "B", [Z])])
        user.tier_expires_at = datetime.utcnow() - timedelta(days=1)
        db.commit()
        assert whole(client, auth, user, sid).status_code == 403

    def test_someone_elses_series_is_not_found(self, client, db, auth, owner, make_user):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z]), book(db, owner, "B", [Z])])
        other = make_user("high", expires_at=datetime.utcnow() + timedelta(days=5))
        res = whole(client, auth, other, sid)
        assert res.status_code == 404 and res.json()["detail"] == "Koleksi tidak ditemukan."

    def test_an_unknown_series_is_not_found(self, client, auth, owner):
        assert whole(client, auth, owner, 99999).status_code == 404

    def test_the_plan_is_checked_before_the_owner(self, client, db, auth, owner, make_user):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z]), book(db, owner, "B", [Z])])
        assert whole(client, auth, make_user("free"), sid).status_code == 403

    def test_the_owner_is_checked_before_the_progress(self, client, db, auth, owner, make_user):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z]), book(db, owner, "B", [Z], status="analyzing")])
        other = make_user("high", expires_at=datetime.utcnow() + timedelta(days=5))
        assert whole(client, auth, other, sid).status_code == 404


class TestNotReady:
    @pytest.mark.parametrize("status", ["analyzing", "queued", "reading", "failed", "not_novel", "uploaded"])
    def test_every_part_must_be_done(self, client, db, auth, owner, status):
        sid = series(client, auth, owner, [book(db, owner, "Bagian Satu", [Z]), book(db, owner, "Bagian Dua", [Z], status=status)])
        res = whole(client, auth, owner, sid)
        assert res.status_code == 409
        assert res.json()["detail"] == "Buku Utuh bisa disusun setelah semua bagian selesai dianalisis. Belum selesai: Bagian Dua."

    def test_every_unfinished_title_is_named(self, client, db, auth, owner):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z], status="queued"), book(db, owner, "B", [Z]), book(db, owner, "C", [Z], status="failed")])
        assert whole(client, auth, owner, sid).json()["detail"].endswith("Belum selesai: A, C.")

    def test_a_finished_series_answers(self, client, db, auth, owner):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z]), book(db, owner, "B", [Z])])
        assert whole(client, auth, owner, sid).status_code == 200


class TestCombinedRating:
    def pair(self, client, db, auth, owner, first, second, **kw):
        sid = series(client, auth, owner, [book(db, owner, "Satu", first, **kw), book(db, owner, "Dua", second, **kw)])
        return whole(client, auth, owner, sid).json()

    def test_two_parts_that_are_general_alone_are_mature_together(self, client, db, auth, owner):
        body = self.pair(client, db, auth, owner, [S] + [Z] * 99, [S] + [Z] * 99)
        assert [p["rating"] for p in body["parts"]] == ["General", "General"]
        assert body["rating"] == "Mature" and body["age_range"] == "17+"
        sexual = next(d for d in body["dimensions"] if d["key"] == "sexual")
        assert (sexual["percent"], sexual["paragraphs"]) == (1.0, 2)
        assert any("1,0%" in r for r in body["reasons"])

    def test_the_numbers_come_from_all_paragraphs(self, client, db, auth, owner):
        body = self.pair(client, db, auth, owner, [V] + [Z] * 9, [S, S, V] + [Z] * 7)
        dims = {d["key"]: (d["percent"], d["paragraphs"]) for d in body["dimensions"]}
        assert dims == {"violence": (10.0, 2), "sexual": (10.0, 2), "profanity": (0.0, 0)}
        assert body["paragraph_count"] == 20 and body["adult_percent"] == 20.0
        assert body["rating"] == "Mature"

    def test_the_dimensions_come_in_a_fixed_order_with_thresholds(self, client, db, auth, owner):
        body = self.pair(client, db, auth, owner, [Z], [Z])
        assert [(d["key"], d["label"], d["threshold"]) for d in body["dimensions"]] == [
            ("violence", "Kekerasan", 0.8), ("sexual", "Konten seksual", 0.5), ("profanity", "Bahasa kasar", 0.5),
        ]

    def test_a_clean_series_is_general(self, client, db, auth, owner):
        body = self.pair(client, db, auth, owner, [Z] * 5, [Z] * 5)
        assert body["rating"] == "General" and body["age_range"] == "Semua umur" and body["adult_percent"] == 0.0

    def test_explicit_needs_three_paragraphs_across_the_parts(self, client, db, auth, owner):
        body = self.pair(client, db, auth, owner, [S, S] + [Z] * 28, [S] + [Z] * 29)
        assert body["rating"] == "Explicit" and body["age_range"] == "21+"

    def test_a_percentage_without_enough_paragraphs_does_not_count(self, client, db, auth, owner):
        body = self.pair(client, db, auth, owner, [S], [Z])
        assert body["rating"] != "Explicit" and next(d for d in body["dimensions"] if d["key"] == "sexual")["percent"] == 50.0

    @pytest.mark.parametrize("score,counted", [(0.5, 1), (0.4999, 0)])
    def test_the_sexual_threshold_is_inclusive(self, client, db, auth, owner, score, counted):
        body = self.pair(client, db, auth, owner, [(0.0, score, 0.0)] + [Z] * 9, [Z] * 10)
        assert next(d for d in body["dimensions"] if d["key"] == "sexual")["paragraphs"] == counted

    @pytest.mark.parametrize("score,counted", [(0.8, 1), (0.79, 0)])
    def test_the_violence_threshold_is_inclusive(self, client, db, auth, owner, score, counted):
        body = self.pair(client, db, auth, owner, [(0.0, 0.0, score)] + [Z] * 9, [Z] * 10)
        assert next(d for d in body["dimensions"] if d["key"] == "violence")["paragraphs"] == counted

    def test_profanity_is_shown_but_never_changes_the_rating(self, client, db, auth, owner):
        body = self.pair(client, db, auth, owner, [P] * 5 + [Z] * 5, [P] * 5 + [Z] * 5)
        assert next(d for d in body["dimensions"] if d["key"] == "profanity")["percent"] == 50.0
        assert body["rating"] == "General" and body["adult_percent"] == 0.0
        assert not any("kasar" in r.lower() for r in body["reasons"])

    def test_percentages_are_rounded_to_one_decimal(self, client, db, auth, owner):
        body = self.pair(client, db, auth, owner, [V, Z, Z], [Z] * 3)
        assert next(d for d in body["dimensions"] if d["key"] == "violence")["percent"] == 16.7

    def test_a_paragraph_that_is_both_counts_once_as_adult_content(self, client, db, auth, owner):
        body = self.pair(client, db, auth, owner, [(0.0, 0.9, 0.9)] + [Z] * 9, [Z] * 10)
        assert body["adult_percent"] == 5.0

    def test_parts_without_paragraphs_do_not_crash(self, client, db, auth, owner):
        body = self.pair(client, db, auth, owner, [], [])
        assert body["paragraph_count"] == 0 and body["rating"] == "General" and body["adult_percent"] == 0.0
        assert all(d["percent"] == 0.0 for d in body["dimensions"])

    def test_the_note_about_profanity_is_included(self, client, db, auth, owner):
        assert "Bahasa kasar" in self.pair(client, db, auth, owner, [Z], [Z])["note"]

    def test_paragraphs_outside_the_series_are_not_counted(self, client, db, auth, owner):
        book(db, owner, "Lepas", [V] * 50)
        body = self.pair(client, db, auth, owner, [Z] * 5, [Z] * 5)
        assert next(d for d in body["dimensions"] if d["key"] == "violence")["paragraphs"] == 0


class TestTotals:
    def test_pages_chapters_and_paragraphs_are_summed(self, client, db, auth, owner):
        sid = series(client, auth, owner, [
            book(db, owner, "A", [Z] * 4, pages=120, chapters=2), book(db, owner, "B", [Z] * 6, pages=80, chapters=3),
        ])
        body = whole(client, auth, owner, sid).json()
        assert (body["part_count"], body["page_count"], body["chapter_count"], body["paragraph_count"]) == (2, 200, 5, 10)

    def test_the_weight_of_the_story_is_averaged_by_paragraphs(self, client, db, auth, owner):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z] * 10, heaviness=20.0), book(db, owner, "B", [Z] * 30, heaviness=50.0)])
        assert whole(client, auth, owner, sid).json()["heaviness"] == 42.5

    def test_a_part_without_a_weight_is_left_out_of_the_average(self, client, db, auth, owner):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z] * 10, heaviness=30.0), book(db, owner, "B", [Z] * 90, heaviness=None)])
        assert whole(client, auth, owner, sid).json()["heaviness"] == 30.0

    def test_no_weights_at_all_gives_none(self, client, db, auth, owner):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z]), book(db, owner, "B", [Z])])
        assert whole(client, auth, owner, sid).json()["heaviness"] is None


class TestParts:
    def test_the_parts_follow_the_reading_order_with_numbers_from_one(self, client, db, auth, owner):
        a, b, c = book(db, owner, "A", [Z]), book(db, owner, "B", [Z]), book(db, owner, "C", [Z])
        sid = series(client, auth, owner, [c, a, b])
        parts = whole(client, auth, owner, sid).json()["parts"]
        assert [(p["position"], p["title"]) for p in parts] == [(1, "C"), (2, "A"), (3, "B")]

    def test_each_part_shows_what_was_stored_for_it(self, client, db, auth, owner):
        first = book(db, owner, "A", [Z] * 3, pages=77, rating="Teen", adult=12.5, heaviness=33.3)
        second = book(db, owner, "B", [Z] * 2, rating="General")
        sid = series(client, auth, owner, [first, second])
        part = whole(client, auth, owner, sid).json()["parts"][0]
        assert part == {
            "id": first.id, "position": 1, "title": "A", "page_count": 77, "paragraph_count": 3, "status": "done",
            "rating": "Teen", "age_range": "13+", "adult_percent": 12.5, "heaviness": 33.3,
        }

    def test_the_answer_has_exactly_the_documented_fields(self, client, db, auth, owner):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z]), book(db, owner, "B", [Z])])
        assert set(whole(client, auth, owner, sid).json()) == {
            "id", "name", "part_count", "page_count", "chapter_count", "paragraph_count", "rating", "age_range",
            "dimensions", "reasons", "note", "adult_percent", "heaviness", "parts",
        }

    def test_the_name_is_the_series_name(self, client, db, auth, owner):
        sid = series(client, auth, owner, [book(db, owner, "A", [Z]), book(db, owner, "B", [Z])], name="Trilogi Bulan")
        assert whole(client, auth, owner, sid).json()["name"] == "Trilogi Bulan"


class TestFollowsTheSeries:
    def test_reordering_the_series_reorders_the_parts(self, client, db, auth, owner):
        a, b = book(db, owner, "A", [Z]), book(db, owner, "B", [Z])
        sid = series(client, auth, owner, [a, b])
        client.put(f"/collections/{sid}", json={"name": "Seri Uji", "document_ids": [b.id, a.id]}, headers=auth(owner))
        assert [p["title"] for p in whole(client, auth, owner, sid).json()["parts"]] == ["B", "A"]

    def test_a_deleted_part_leaves_the_result(self, client, db, auth, owner):
        a, b, c = book(db, owner, "A", [S] * 5), book(db, owner, "B", [Z] * 5), book(db, owner, "C", [Z] * 5)
        sid = series(client, auth, owner, [a, b, c])
        assert whole(client, auth, owner, sid).json()["paragraph_count"] == 15
        client.delete(f"/documents/{a.id}", headers=auth(owner))
        body = whole(client, auth, owner, sid).json()
        assert body["part_count"] == 2 and body["paragraph_count"] == 10 and body["rating"] == "General"

    def test_a_series_with_one_part_left_still_answers(self, client, db, auth, owner):
        a, b = book(db, owner, "A", [Z] * 3), book(db, owner, "B", [Z] * 3)
        sid = series(client, auth, owner, [a, b])
        client.delete(f"/documents/{b.id}", headers=auth(owner))
        res = whole(client, auth, owner, sid)
        assert res.status_code == 200 and res.json()["part_count"] == 1

    def test_a_part_that_is_still_being_analysed_blocks_until_it_finishes(self, client, db, auth, owner):
        a, b = book(db, owner, "A", [Z]), book(db, owner, "B", [Z], status="analyzing")
        sid = series(client, auth, owner, [a, b])
        assert whole(client, auth, owner, sid).status_code == 409
        b.status = "done"
        db.commit()
        assert whole(client, auth, owner, sid).status_code == 200


class TestNoSideEffects:
    def test_it_makes_no_call_to_the_ai_and_uses_no_quota(self, client, db, auth, owner, monkeypatch):
        def forbidden(*args, **kwargs):
            raise AssertionError("Buku Utuh tidak boleh memanggil LLM")

        monkeypatch.setattr(summarizer, "_generate", forbidden)
        sid = series(client, auth, owner, [book(db, owner, "A", [S, Z]), book(db, owner, "B", [Z, V])])
        assert whole(client, auth, owner, sid).status_code == 200
        assert db.query(models.UsageQuota).count() == 0

    def test_it_changes_nothing_that_is_stored(self, client, db, auth, owner):
        a, b = book(db, owner, "A", [S, Z], rating="General"), book(db, owner, "B", [Z, V], rating="General")
        sid = series(client, auth, owner, [a, b])
        whole(client, auth, owner, sid)
        db.expire_all()
        assert db.get(models.Document, a.id).rating == "General" and db.get(models.Document, b.id).rating == "General"
        assert db.get(models.Document, a.id).collection_id == sid
