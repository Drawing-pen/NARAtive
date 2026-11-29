from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from app.db import models
from app.services import whole_summary
from app.services.summarizer import SafetyBlock, SummaryError

LOCKED = "Fitur ini khusus pengguna High Tier."
NOT_DONE = "Buku Utuh bisa disusun setelah semua bagian selesai dianalisis. Belum selesai: "


def part(db, owner, title, summary="Ringkasan keseluruhan bagian ini.", status="done"):
    doc = models.Document(
        user_id=owner.id, title=title, filename=f"{title}.epub", page_count=10, paragraph_count=2, status=status, rating="General",
        pct_sexual=0.0, pct_violence=0.0, pct_profanity=0.0, pct_adult=0.0, summary=summary, summary_status="done" if summary else None,
        analyzed_at=datetime.utcnow() if status == "done" else None,
    )
    db.add(doc)
    db.commit()
    return doc


def make_series(client, auth, owner, docs, name="Trilogi Bulan"):
    res = client.post("/collections", json={"name": name, "document_ids": [d.id for d in docs]}, headers=auth(owner))
    assert res.status_code == 201, res.text
    return res.json()["id"]


def get(client, auth, user, sid):
    return client.get(f"/collections/{sid}/whole/summary", headers=auth(user))


def post(client, auth, user, sid):
    return client.post(f"/collections/{sid}/whole/summary", headers=auth(user))


def stored(db, sid):
    db.expire_all()
    return db.get(models.Collection, sid)


@pytest.fixture
def owner(make_user):
    return make_user("high", expires_at=datetime.utcnow() + timedelta(days=20))


@pytest.fixture
def trio(db, owner):
    return [part(db, owner, "Bulan Satu", "Raib bertemu Seli."), part(db, owner, "Bulan Dua", "Mereka menembus dunia lain."), part(db, owner, "Bulan Tiga", "Perjalanan berakhir di rumah.")]


@pytest.fixture
def sid(client, auth, owner, trio):
    return make_series(client, auth, owner, trio)


@pytest.fixture
def started(monkeypatch):
    seen = []
    monkeypatch.setattr(whole_summary, "start", lambda collection_id: seen.append(collection_id))
    monkeypatch.setattr(whole_summary, "configured", lambda: True)
    return seen


@pytest.fixture
def ai(monkeypatch):
    state = SimpleNamespace(calls=[], answer="  Raib dan Seli menempuh tiga dunia lalu pulang.  ", error=None)

    def fake(prompt, **kwargs):
        state.calls.append({"prompt": prompt, **kwargs})
        if state.error is not None:
            raise state.error
        return state.answer

    monkeypatch.setattr(whole_summary, "_generate", fake)
    return state


class TestAccess:
    @pytest.mark.parametrize("call", [get, post])
    def test_login_is_required(self, client, call):
        res = client.get("/collections/1/whole/summary") if call is get else client.post("/collections/1/whole/summary")
        assert res.status_code == 401

    @pytest.mark.parametrize("call", [get, post])
    @pytest.mark.parametrize("tier", ["free", "middle"])
    def test_lower_plans_are_locked(self, client, db, auth, make_user, sid, call, tier):
        user = make_user(tier, expires_at=datetime.utcnow() + timedelta(days=5) if tier != "free" else None)
        res = call(client, auth, user, sid)
        assert res.status_code == 403 and res.json()["detail"] == LOCKED

    @pytest.mark.parametrize("call", [get, post])
    def test_someone_elses_series_is_not_found(self, client, auth, make_user, sid, call):
        other = make_user("high", expires_at=datetime.utcnow() + timedelta(days=5))
        res = call(client, auth, other, sid)
        assert res.status_code == 404 and res.json()["detail"] == "Koleksi tidak ditemukan."

    @pytest.mark.parametrize("call", [get, post])
    def test_an_unknown_series_is_not_found(self, client, auth, owner, call):
        assert call(client, auth, owner, 99999).status_code == 404

    def test_the_plan_is_checked_before_the_owner(self, client, auth, make_user, sid):
        assert get(client, auth, make_user("free"), sid).status_code == 403


class TestStatus:
    def test_a_fresh_series_has_no_summary_but_is_ready(self, client, auth, owner, sid):
        body = get(client, auth, owner, sid).json()
        assert body["status"] is None and body["overall"] is None and body["at"] is None
        assert body["ready"] is True and body["outdated"] is False

    def test_the_parts_are_listed_in_reading_order(self, client, auth, owner, sid):
        parts = get(client, auth, owner, sid).json()["parts"]
        assert [(p["position"], p["title"], p["has_summary"], p["status"]) for p in parts] == [
            (1, "Bulan Satu", True, "done"), (2, "Bulan Dua", True, "done"), (3, "Bulan Tiga", True, "done"),
        ]

    def test_a_part_without_a_summary_makes_it_not_ready(self, client, db, auth, owner, trio):
        trio[1].summary, trio[1].summary_status = None, None
        db.commit()
        body = get(client, auth, owner, make_series(client, auth, owner, trio)).json()
        assert body["ready"] is False and [p["has_summary"] for p in body["parts"]] == [True, False, True]

    def test_a_blank_summary_counts_as_missing(self, client, db, auth, owner, trio):
        trio[0].summary = "   "
        db.commit()
        assert get(client, auth, owner, make_series(client, auth, owner, trio)).json()["ready"] is False

    def test_a_part_that_is_not_done_makes_it_not_ready(self, client, db, auth, owner, trio):
        trio[2].status = "analyzing"
        db.commit()
        body = get(client, auth, owner, make_series(client, auth, owner, trio)).json()
        assert body["ready"] is False and body["parts"][2]["status"] == "analyzing"

    def test_it_always_answers_so_the_page_can_explain_what_is_missing(self, client, db, auth, owner, trio):
        trio[0].status = "failed"
        db.commit()
        assert get(client, auth, owner, make_series(client, auth, owner, trio)).status_code == 200

    def test_the_answer_has_exactly_the_documented_fields(self, client, auth, owner, sid):
        body = get(client, auth, owner, sid).json()
        assert set(body) == {"status", "overall", "at", "outdated", "ready", "parts"}
        assert set(body["parts"][0]) == {"id", "position", "title", "status", "has_summary"}


class TestStart:
    def test_it_starts_one_job_and_marks_the_series_running(self, client, db, auth, owner, sid, started):
        res = post(client, auth, owner, sid)
        assert res.status_code == 202 and res.json()["status"] == "running" and started == [sid]
        assert stored(db, sid).summary_status == "running"

    def test_the_answer_has_the_same_shape_as_the_status(self, client, auth, owner, sid, started):
        assert set(post(client, auth, owner, sid).json()) == {"status", "overall", "at", "outdated", "ready", "parts"}

    def test_asking_again_while_running_starts_nothing_more(self, client, auth, owner, sid, started):
        post(client, auth, owner, sid)
        res = post(client, auth, owner, sid)
        assert res.status_code == 202 and started == [sid]

    def test_a_failed_run_can_be_started_again(self, client, db, auth, owner, sid, started):
        col = stored(db, sid)
        col.summary_status = "failed"
        db.commit()
        post(client, auth, owner, sid)
        assert started == [sid]

    def test_a_finished_summary_can_be_made_again_and_stays_until_then(self, client, db, auth, owner, sid, started):
        col = stored(db, sid)
        col.summary, col.summary_status = "Rangkuman lama.", "done"
        db.commit()
        res = post(client, auth, owner, sid)
        assert started == [sid] and res.json()["overall"] == "Rangkuman lama."
        assert stored(db, sid).summary == "Rangkuman lama."

    def test_unfinished_parts_are_named_in_a_conflict(self, client, db, auth, owner, trio, started):
        trio[0].status, trio[2].status = "queued", "failed"
        db.commit()
        res = post(client, auth, owner, make_series(client, auth, owner, trio))
        assert res.status_code == 409 and res.json()["detail"] == NOT_DONE + "Bulan Satu, Bulan Tiga." and started == []

    def test_parts_without_a_summary_are_named_in_a_conflict(self, client, db, auth, owner, trio, started):
        trio[1].summary, trio[1].summary_status = None, None
        db.commit()
        res = post(client, auth, owner, make_series(client, auth, owner, trio))
        assert res.status_code == 409 and res.json()["detail"] == "Buat rangkuman tiap bagian dulu. Belum ada rangkuman: Bulan Dua." and started == []

    def test_unfinished_analysis_is_reported_before_missing_summaries(self, client, db, auth, owner, trio, started):
        trio[0].status = "analyzing"
        trio[1].summary = None
        db.commit()
        assert post(client, auth, owner, make_series(client, auth, owner, trio)).json()["detail"].startswith(NOT_DONE)

    def test_without_an_ai_service_it_is_unavailable_and_nothing_changes(self, client, db, auth, owner, sid, started, monkeypatch):
        monkeypatch.setattr(whole_summary, "configured", lambda: False)
        res = post(client, auth, owner, sid)
        assert res.status_code == 503 and res.json()["detail"] == "Layanan rangkuman belum diatur di server (GEMINI_API_KEY kosong)."
        assert started == [] and stored(db, sid).summary_status is None

    def test_it_uses_no_analysis_quota(self, client, db, auth, owner, sid, started):
        post(client, auth, owner, sid)
        assert db.query(models.UsageQuota).count() == 0

    def test_a_refusal_leaves_the_stored_summary_alone(self, client, db, auth, owner, trio, started):
        sid = make_series(client, auth, owner, trio)
        col = stored(db, sid)
        col.summary, col.summary_status = "Lama.", "done"
        trio[0].status = "analyzing"
        db.commit()
        post(client, auth, owner, sid)
        assert stored(db, sid).summary == "Lama." and stored(db, sid).summary_status == "done"


class TestRun:
    def start(self, db, sid):
        col = stored(db, sid)
        col.summary_status = "running"
        db.commit()
        whole_summary.run(sid)
        return stored(db, sid)

    def test_one_call_is_made(self, db, sid, ai):
        self.start(db, sid)
        assert len(ai.calls) == 1

    def test_the_prompt_names_the_series_and_numbers_every_part_in_order(self, db, sid, ai):
        self.start(db, sid)
        prompt = ai.calls[0]["prompt"]
        assert "Trilogi Bulan" in prompt and "3 bagian" in prompt
        positions = [prompt.index(text) for text in ("Raib bertemu Seli.", "Mereka menembus dunia lain.", "Perjalanan berakhir di rumah.")]
        assert positions == sorted(positions)
        assert all(f"Bagian {n}" in prompt for n in (1, 2, 3))

    def test_the_prompt_asks_for_one_flowing_summary_in_indonesian(self, db, sid, ai):
        self.start(db, sid)
        prompt = ai.calls[0]["prompt"]
        assert "6 sampai 10 kalimat" in prompt and "Indonesia" in prompt

    def test_the_call_is_labelled_for_the_log(self, db, sid, ai):
        self.start(db, sid)
        assert ai.calls[0]["purpose"] == "rangkuman buku utuh"

    def test_the_result_is_tidied_and_saved(self, db, sid, ai):
        col = self.start(db, sid)
        assert col.summary == "Raib dan Seli menempuh tiga dunia lalu pulang." and col.summary_status == "done"
        assert abs((datetime.utcnow() - col.summary_at).total_seconds()) < 60

    def test_the_basis_is_the_fingerprint_of_the_parts_at_that_time(self, db, sid, ai):
        col = self.start(db, sid)
        docs = db.query(models.Document).filter_by(collection_id=sid).order_by(models.Document.position).all()
        assert col.summary_basis == whole_summary.fingerprint(docs) and len(col.summary_basis) == 64

    def test_a_very_long_input_is_cut_to_the_limit(self, db, owner, client, auth, ai):
        docs = [part(db, owner, f"Bagian {n}", "kata " * 40_000) for n in range(2)]
        sid = make_series(client, auth, owner, docs)
        self.start(db, sid)
        assert len(ai.calls[0]["prompt"]) < whole_summary.MAX_CHARS + 2_000

    @pytest.mark.parametrize("error", [SummaryError("mati"), SafetyBlock("ditahan"), ValueError("aneh"), RuntimeError("tak terduga")])
    def test_a_failure_marks_the_run_failed_and_keeps_the_old_summary(self, db, sid, ai, error):
        col = stored(db, sid)
        col.summary = "Rangkuman lama."
        db.commit()
        ai.error = error
        result = self.start(db, sid)
        assert result.summary_status == "failed" and result.summary == "Rangkuman lama."

    @pytest.mark.parametrize("answer", ["", "   ", "\n\n"])
    def test_an_empty_answer_counts_as_a_failure(self, db, sid, ai, answer):
        ai.answer = answer
        result = self.start(db, sid)
        assert result.summary_status == "failed" and result.summary is None

    def test_a_series_that_became_unready_fails_without_asking_the_ai(self, db, sid, ai, trio):
        trio[0].summary = None
        db.commit()
        assert self.start(db, sid).summary_status == "failed" and ai.calls == []

    def test_a_deleted_series_does_not_crash(self, db, ai):
        whole_summary.run(99999)
        assert ai.calls == []

    def test_a_second_success_replaces_the_text_and_the_time(self, db, sid, ai):
        first = self.start(db, sid).summary_at
        ai.answer = "Versi kedua."
        second = self.start(db, sid)
        assert second.summary == "Versi kedua." and second.summary_at >= first


class TestOutdated:
    def finished(self, db, sid, ai):
        col = stored(db, sid)
        col.summary_status = "running"
        db.commit()
        whole_summary.run(sid)

    def test_a_fresh_summary_is_not_outdated(self, client, db, auth, owner, sid, ai):
        self.finished(db, sid, ai)
        body = get(client, auth, owner, sid).json()
        assert body["status"] == "done" and body["outdated"] is False and body["overall"]

    def test_changing_a_part_summary_makes_it_outdated(self, client, db, auth, owner, sid, ai, trio):
        self.finished(db, sid, ai)
        trio[1].summary = "Rangkuman bagian dua yang dibuat ulang."
        db.commit()
        assert get(client, auth, owner, sid).json()["outdated"] is True

    def test_reordering_the_series_makes_it_outdated(self, client, db, auth, owner, sid, ai, trio):
        self.finished(db, sid, ai)
        client.put(f"/collections/{sid}", json={"name": "Trilogi Bulan", "document_ids": [trio[2].id, trio[1].id, trio[0].id]}, headers=auth(owner))
        assert get(client, auth, owner, sid).json()["outdated"] is True

    def test_removing_a_part_makes_it_outdated(self, client, db, auth, owner, sid, ai, trio):
        self.finished(db, sid, ai)
        client.delete(f"/documents/{trio[2].id}", headers=auth(owner))
        assert get(client, auth, owner, sid).json()["outdated"] is True

    def test_renaming_the_series_or_a_part_does_not_make_it_outdated(self, client, db, auth, owner, sid, ai, trio):
        self.finished(db, sid, ai)
        client.put(f"/collections/{sid}", json={"name": "Nama Baru", "document_ids": [d.id for d in trio]}, headers=auth(owner))
        client.patch(f"/documents/{trio[0].id}", json={"title": "Judul Baru"}, headers=auth(owner))
        assert get(client, auth, owner, sid).json()["outdated"] is False

    def test_making_it_again_clears_the_flag(self, client, db, auth, owner, sid, ai, trio):
        self.finished(db, sid, ai)
        trio[0].summary = "Berubah."
        db.commit()
        assert get(client, auth, owner, sid).json()["outdated"] is True
        self.finished(db, sid, ai)
        assert get(client, auth, owner, sid).json()["outdated"] is False

    def test_a_series_without_a_summary_is_never_outdated(self, client, db, auth, owner, sid, trio):
        trio[0].summary = "Berubah."
        db.commit()
        assert get(client, auth, owner, sid).json()["outdated"] is False


class TestFingerprint:
    def docs(self, db, owner, texts):
        return [part(db, owner, f"B{i}", text) for i, text in enumerate(texts)]

    def test_it_is_stable(self, db, owner):
        docs = self.docs(db, owner, ["a", "b"])
        assert whole_summary.fingerprint(docs) == whole_summary.fingerprint(docs)

    def test_order_matters(self, db, owner):
        docs = self.docs(db, owner, ["a", "b"])
        assert whole_summary.fingerprint(docs) != whole_summary.fingerprint(list(reversed(docs)))

    def test_the_text_matters(self, db, owner):
        docs = self.docs(db, owner, ["a", "b"])
        before = whole_summary.fingerprint(docs)
        docs[1].summary = "c"
        assert whole_summary.fingerprint(docs) != before

    def test_titles_do_not_matter(self, db, owner):
        docs = self.docs(db, owner, ["a", "b"])
        before = whole_summary.fingerprint(docs)
        docs[0].title = "Judul lain"
        assert whole_summary.fingerprint(docs) == before


class TestRestart:
    def test_a_run_left_over_from_a_crash_is_marked_failed(self, db, client, auth, owner, sid):
        col = stored(db, sid)
        col.summary_status = "running"
        db.commit()
        whole_summary.reset_stale()
        assert stored(db, sid).summary_status == "failed"

    def test_finished_and_untouched_series_are_left_alone(self, db, client, auth, owner, trio):
        first = make_series(client, auth, owner, trio[:2], name="Satu")
        second = make_series(client, auth, owner, trio[1:], name="Dua")
        col = stored(db, first)
        col.summary_status = "done"
        db.commit()
        whole_summary.reset_stale()
        assert stored(db, first).summary_status == "done" and stored(db, second).summary_status is None


class TestEndToEnd:
    def test_ask_then_read_the_result(self, client, db, auth, owner, sid, ai, monkeypatch):
        monkeypatch.setattr(whole_summary, "configured", lambda: True)
        monkeypatch.setattr(whole_summary, "start", lambda collection_id: whole_summary.run(collection_id))
        assert post(client, auth, owner, sid).status_code == 202
        body = get(client, auth, owner, sid).json()
        assert body["status"] == "done" and body["overall"] == "Raib dan Seli menempuh tiga dunia lalu pulang." and body["at"]
        assert db.query(models.UsageQuota).count() == 0

    def test_the_result_is_private_to_the_owner(self, client, db, auth, owner, sid, ai, make_user, monkeypatch):
        monkeypatch.setattr(whole_summary, "configured", lambda: True)
        monkeypatch.setattr(whole_summary, "start", lambda collection_id: whole_summary.run(collection_id))
        post(client, auth, owner, sid)
        stranger = make_user("high", expires_at=datetime.utcnow() + timedelta(days=5))
        assert get(client, auth, stranger, sid).status_code == 404

    def test_deleting_the_series_removes_the_summary(self, client, db, auth, owner, sid, ai, monkeypatch):
        monkeypatch.setattr(whole_summary, "configured", lambda: True)
        monkeypatch.setattr(whole_summary, "start", lambda collection_id: whole_summary.run(collection_id))
        post(client, auth, owner, sid)
        client.delete(f"/collections/{sid}", headers=auth(owner))
        assert get(client, auth, owner, sid).status_code == 404
