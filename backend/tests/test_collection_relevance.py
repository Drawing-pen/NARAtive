import json
from types import SimpleNamespace

import pytest

from app.db import models
from app.services import collection_relevance
from app.services.summarizer import SummaryError

URL = "/collections/relevance"


@pytest.fixture
def owner(make_user):
    return make_user("free")


def book(db, owner, title, text="Raib dan Seli menembus dunia lain bersama Ali.", status="done"):
    doc = models.Document(user_id=owner.id, title=title, filename=f"{title}.epub", page_count=10, paragraph_count=1, status=status)
    if text:
        doc.paragraphs = [models.Paragraph(idx=0, chapter_no=1, text=text, profanity=0.0, sexual=0.0, violence=0.0)]
    db.add(doc)
    db.commit()
    return doc


@pytest.fixture
def ai(monkeypatch):
    state = SimpleNamespace(calls=[], flag=set(), error=None, configured=True, raw=None)

    def fake(prompt, **kwargs):
        state.calls.append({"prompt": prompt, **kwargs})
        if state.error is not None:
            raise state.error
        if state.raw is not None:
            return state.raw
        count = prompt.count("<buku nomor=")
        return json.dumps({"buku": [{"nomor": n, "berhubungan": n not in state.flag, "alasan": f"Alasan {n}."} for n in range(2, count + 1)]})

    monkeypatch.setattr(collection_relevance, "_generate", fake)
    monkeypatch.setattr(collection_relevance, "configured", lambda: state.configured)
    return state


def check(client, auth, user, ids, anchor=None):
    body = {"document_ids": ids}
    if anchor is not None:
        body["anchor_id"] = anchor
    return client.post(URL, json=body, headers=auth(user))


class TestInput:
    def test_login_is_required(self, client):
        assert client.post(URL, json={"document_ids": [1, 2]}).status_code == 401

    def test_at_least_two_books_are_needed(self, client, db, auth, owner, ai):
        a = book(db, owner, "A")
        res = check(client, auth, owner, [a.id])
        assert res.status_code == 400 and res.json()["detail"] == "Pilih minimal 2 buku untuk diperiksa."

    def test_the_same_book_twice_counts_once(self, client, db, auth, owner, ai):
        a = book(db, owner, "A")
        assert check(client, auth, owner, [a.id, a.id]).status_code == 400

    def test_the_anchor_must_be_one_of_the_books(self, client, db, auth, owner, ai):
        a, b, c = book(db, owner, "A"), book(db, owner, "B"), book(db, owner, "C")
        res = check(client, auth, owner, [a.id, b.id], anchor=c.id)
        assert res.status_code == 400 and res.json()["detail"] == "Buku acuan harus salah satu buku yang dipilih."

    def test_someone_elses_book_is_not_found(self, client, db, auth, owner, make_user, ai):
        a = book(db, owner, "A")
        stranger = book(db, make_user("free"), "Orang lain")
        res = check(client, auth, owner, [a.id, stranger.id])
        assert res.status_code == 404 and res.json()["detail"] == "Ada e-book yang tidak ditemukan."

    def test_an_unknown_book_is_not_found(self, client, db, auth, owner, ai):
        a = book(db, owner, "A")
        assert check(client, auth, owner, [a.id, 99999]).status_code == 404

    def test_every_plan_may_use_it(self, client, db, auth, make_user, ai):
        from datetime import datetime, timedelta

        for tier in ("free", "middle", "high"):
            user = make_user(tier, expires_at=datetime.utcnow() + timedelta(days=5) if tier != "free" else None)
            a, b = book(db, user, "A"), book(db, user, "B")
            assert check(client, auth, user, [a.id, b.id]).status_code == 200


class TestVerdict:
    def test_related_books_are_not_flagged(self, client, db, auth, owner, ai):
        a, b, c = book(db, owner, "A"), book(db, owner, "B"), book(db, owner, "C")
        res = check(client, auth, owner, [a.id, b.id, c.id])
        assert res.json() == {"checked": True, "flagged": []}

    def test_an_unrelated_book_is_flagged_with_its_reason(self, client, db, auth, owner, ai):
        a, b, c = book(db, owner, "Bulan"), book(db, owner, "Matahari"), book(db, owner, "Resep Kue")
        ai.flag = {3}
        res = check(client, auth, owner, [a.id, b.id, c.id])
        assert res.json() == {"checked": True, "flagged": [{"id": c.id, "title": "Resep Kue", "reason": "Alasan 3."}]}

    def test_the_anchor_defaults_to_the_first_book(self, client, db, auth, owner, ai):
        a, b = book(db, owner, "Pertama"), book(db, owner, "Kedua")
        check(client, auth, owner, [a.id, b.id])
        prompt = ai.calls[0]["prompt"]
        assert prompt.index('judul="Pertama"') < prompt.index('judul="Kedua"')
        assert '<buku nomor="1" judul="Pertama">' in prompt

    def test_a_chosen_anchor_is_numbered_first(self, client, db, auth, owner, ai):
        a, b, c = book(db, owner, "A"), book(db, owner, "B"), book(db, owner, "C")
        check(client, auth, owner, [a.id, b.id, c.id], anchor=c.id)
        prompt = ai.calls[0]["prompt"]
        assert '<buku nomor="1" judul="C">' in prompt
        assert '<buku nomor="2" judul="A">' in prompt and '<buku nomor="3" judul="B">' in prompt

    def test_the_anchor_itself_is_never_flagged(self, client, db, auth, owner, ai):
        a, b = book(db, owner, "A"), book(db, owner, "B")
        ai.raw = json.dumps({"buku": [{"nomor": 1, "berhubungan": False, "alasan": "x"}, {"nomor": 2, "berhubungan": True, "alasan": "y"}]})
        assert check(client, auth, owner, [a.id, b.id]).json()["flagged"] == []

    def test_unknown_numbers_and_malformed_items_are_ignored(self, client, db, auth, owner, ai):
        a, b = book(db, owner, "A"), book(db, owner, "B")
        ai.raw = json.dumps({"buku": [{"nomor": 9, "berhubungan": False, "alasan": "x"}, "bukan objek", {"nomor": "2", "berhubungan": False, "alasan": "y"}]})
        assert check(client, auth, owner, [a.id, b.id]).json() == {"checked": True, "flagged": []}

    def test_a_missing_reason_gets_a_default(self, client, db, auth, owner, ai):
        a, b = book(db, owner, "A"), book(db, owner, "B")
        ai.raw = json.dumps({"buku": [{"nomor": 2, "berhubungan": False, "alasan": ""}]})
        flagged = check(client, auth, owner, [a.id, b.id]).json()["flagged"]
        assert flagged[0]["reason"] == "Tampak tidak berhubungan dengan buku acuan."

    def test_a_long_reason_is_trimmed(self, client, db, auth, owner, ai):
        a, b = book(db, owner, "A"), book(db, owner, "B")
        ai.raw = json.dumps({"buku": [{"nomor": 2, "berhubungan": False, "alasan": "x" * 900}]})
        assert len(check(client, auth, owner, [a.id, b.id]).json()["flagged"][0]["reason"]) == 300


class TestWhatIsSent:
    def test_each_book_is_sent_with_a_short_excerpt(self, client, db, auth, owner, ai):
        a, b = book(db, owner, "A", text="Awal " * 600), book(db, owner, "B")
        check(client, auth, owner, [a.id, b.id])
        prompt = ai.calls[0]["prompt"]
        assert "Awal " * 10 in prompt
        assert prompt.count("Awal") <= 1200 // 5 + 1

    def test_only_the_first_paragraphs_are_used(self, client, db, auth, owner, ai):
        a, b = book(db, owner, "A"), book(db, owner, "B")
        a.paragraphs = [models.Paragraph(idx=i, chapter_no=1, text=f"Paragraf-{i}", profanity=0.0, sexual=0.0, violence=0.0) for i in range(30)]
        db.commit()
        check(client, auth, owner, [a.id, b.id])
        prompt = ai.calls[0]["prompt"]
        assert "Paragraf-0" in prompt and "Paragraf-29" not in prompt

    def test_quotes_in_titles_cannot_break_out_of_the_tag(self, client, db, auth, owner, ai):
        a, b = book(db, owner, 'Buku "Satu"'), book(db, owner, "B")
        check(client, auth, owner, [a.id, b.id])
        assert "Buku 'Satu'" in ai.calls[0]["prompt"]

    def test_the_call_uses_a_json_schema_and_a_low_temperature(self, client, db, auth, owner, ai):
        a, b = book(db, owner, "A"), book(db, owner, "B")
        check(client, auth, owner, [a.id, b.id])
        call = ai.calls[0]
        assert call["schema"] is collection_relevance.SCHEMA and call["temperature"] == 0.1 and call["purpose"] == "relevansi seri"

    def test_a_single_call_is_made(self, client, db, auth, owner, ai):
        books = [book(db, owner, f"B{n}") for n in range(5)]
        check(client, auth, owner, [b.id for b in books])
        assert len(ai.calls) == 1

    def test_nothing_is_stored_and_no_quota_is_used(self, client, db, auth, owner, ai):
        a, b = book(db, owner, "A"), book(db, owner, "B")
        before = db.query(models.Collection).count()
        check(client, auth, owner, [a.id, b.id])
        db.expire_all()
        assert db.query(models.Collection).count() == before
        assert db.query(models.UsageQuota).count() == 0


class TestWhenItCannotCheck:
    def test_without_an_ai_service_it_says_it_did_not_check(self, client, db, auth, owner, ai):
        ai.configured = False
        a, b = book(db, owner, "A"), book(db, owner, "B")
        assert check(client, auth, owner, [a.id, b.id]).json() == {"checked": False, "flagged": []}
        assert ai.calls == []

    def test_an_ai_failure_says_it_did_not_check(self, client, db, auth, owner, ai):
        ai.error = SummaryError("gagal")
        a, b = book(db, owner, "A"), book(db, owner, "B")
        assert check(client, auth, owner, [a.id, b.id]).json() == {"checked": False, "flagged": []}

    def test_a_broken_answer_says_it_did_not_check(self, client, db, auth, owner, ai):
        ai.raw = "bukan json"
        a, b = book(db, owner, "A"), book(db, owner, "B")
        assert check(client, auth, owner, [a.id, b.id]).json() == {"checked": False, "flagged": []}

    def test_an_answer_that_is_not_an_object_flags_nothing(self, client, db, auth, owner, ai):
        ai.raw = json.dumps([1, 2, 3])
        a, b = book(db, owner, "A"), book(db, owner, "B")
        assert check(client, auth, owner, [a.id, b.id]).json() == {"checked": True, "flagged": []}

    def test_books_without_readable_text_are_not_compared(self, client, db, auth, owner, ai):
        a, b = book(db, owner, "A", text=""), book(db, owner, "B", text="")
        assert check(client, auth, owner, [a.id, b.id]).json() == {"checked": False, "flagged": []}
        assert ai.calls == []

    def test_an_anchor_without_text_cannot_be_compared(self, client, db, auth, owner, ai):
        a, b = book(db, owner, "A", text=""), book(db, owner, "B")
        assert check(client, auth, owner, [a.id, b.id]).json()["checked"] is False

    def test_a_book_still_being_read_is_never_flagged(self, client, db, auth, owner, ai):
        a, b, c = book(db, owner, "A"), book(db, owner, "Masih dibaca", text="", status="reading"), book(db, owner, "C")
        ai.flag = {2, 3}
        flagged = check(client, auth, owner, [a.id, b.id, c.id]).json()["flagged"]
        assert [f["id"] for f in flagged] == [c.id]
        assert "(naskah belum terbaca)" in ai.calls[0]["prompt"]

    def test_at_most_thirty_books_are_sent(self, client, db, auth, owner, ai):
        books = [book(db, owner, f"B{n}") for n in range(33)]
        check(client, auth, owner, [b.id for b in books])
        assert ai.calls[0]["prompt"].count("<buku nomor=") == 30
