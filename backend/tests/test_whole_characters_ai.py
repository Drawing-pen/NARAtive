import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from app.db import models
from app.services import whole_characters
from tests.test_whole_book import LOCKED, Z, book, series
from tests.test_whole_characters import person, ready, relate

NO_AI = "Penggabungan lewat AI butuh layanan AI (9router atau Gemini) di server."


@pytest.fixture
def owner(make_user):
    return make_user("high", expires_at=datetime.utcnow() + timedelta(days=20))


@pytest.fixture
def ai(monkeypatch):
    state = SimpleNamespace(calls=[], answer=[], fail=False, available=True)

    def merge_safe(entries):
        state.calls.append(entries)
        return None if state.fail else state.answer

    monkeypatch.setattr(whole_characters.character_ai, "merge_safe", merge_safe)
    monkeypatch.setattr(whole_characters.character_ai, "available", lambda: state.available)
    monkeypatch.setattr(whole_characters, "start_merge", lambda collection_id: whole_characters.run_merge(collection_id))
    return state


def status(client, auth, user, sid):
    return client.get(f"/collections/{sid}/whole/characters/merge", headers=auth(user))


def start(client, auth, user, sid):
    return client.post(f"/collections/{sid}/whole/characters/merge", headers=auth(user))


def characters(client, auth, user, sid):
    return client.get(f"/collections/{sid}/whole/characters", headers=auth(user)).json()


def stored(db, sid):
    db.expire_all()
    return db.get(models.Collection, sid)


@pytest.fixture
def world(client, db, auth, owner):
    a, b = ready(db, owner)
    raib_a = person(db, a, "Raib", 10)
    seli_a = person(db, a, "Seli", 6)
    sang_b = person(db, b, "Si Tanpa Bayangan", 8)
    seli_b = person(db, b, "Seli", 4)
    sid = series(client, auth, owner, [a, b])
    return SimpleNamespace(a=a, b=b, sid=sid, raib_a=raib_a, seli_a=seli_a, sang_b=sang_b, seli_b=seli_b)


class TestAccess:
    @pytest.mark.parametrize("call", [status, start])
    def test_login_is_required(self, client, call):
        res = client.get("/collections/1/whole/characters/merge") if call is status else client.post("/collections/1/whole/characters/merge")
        assert res.status_code == 401

    @pytest.mark.parametrize("call", [status, start])
    @pytest.mark.parametrize("tier", ["free", "middle"])
    def test_lower_plans_are_locked(self, client, db, auth, make_user, world, call, tier):
        user = make_user(tier, expires_at=datetime.utcnow() + timedelta(days=5) if tier != "free" else None)
        res = call(client, auth, user, world.sid)
        assert res.status_code == 403 and res.json()["detail"] == LOCKED

    @pytest.mark.parametrize("call", [status, start])
    def test_someone_elses_series_is_not_found(self, client, auth, make_user, world, call):
        other = make_user("high", expires_at=datetime.utcnow() + timedelta(days=5))
        res = call(client, auth, other, world.sid)
        assert res.status_code == 404 and res.json()["detail"] == "Koleksi tidak ditemukan."


class TestStatus:
    def test_fresh_series_has_nothing_stored(self, client, auth, owner, world, ai):
        body = status(client, auth, owner, world.sid).json()
        assert body == {"status": None, "at": None, "merged": 0, "applied": False, "outdated": False, "ready": True, "available": True}

    def test_not_ready_when_a_part_has_no_characters(self, client, db, auth, owner, ai):
        a, b = ready(db, owner)
        b.characters_status = None
        db.commit()
        body = status(client, auth, owner, series(client, auth, owner, [a, b])).json()
        assert body["ready"] is False

    def test_not_ready_when_a_part_is_unfinished(self, client, db, auth, owner, ai):
        a, b = ready(db, owner)
        b.status = "analyzing"
        db.commit()
        assert status(client, auth, owner, series(client, auth, owner, [a, b])).json()["ready"] is False

    def test_reports_whether_ai_is_available(self, client, auth, owner, world, ai):
        ai.available = False
        assert status(client, auth, owner, world.sid).json()["available"] is False


class TestStart:
    def test_unfinished_part_gives_the_standard_message(self, client, db, auth, owner, ai):
        a, b = ready(db, owner)
        b.status = "analyzing"
        db.commit()
        res = start(client, auth, owner, series(client, auth, owner, [a, b]))
        assert res.status_code == 409
        assert res.json()["detail"] == "Buku Utuh bisa disusun setelah semua bagian selesai dianalisis. Belum selesai: B."

    def test_part_without_characters_gives_the_characters_message(self, client, db, auth, owner, ai):
        a, b = ready(db, owner)
        a.characters_status = None
        db.commit()
        res = start(client, auth, owner, series(client, auth, owner, [a, b]))
        assert res.status_code == 409
        assert res.json()["detail"] == "Deteksi tokoh tiap bagian dulu. Belum ada tokoh: A."

    def test_without_ai_the_server_says_so_after_the_readiness_checks(self, client, auth, owner, world, ai):
        ai.available = False
        res = start(client, auth, owner, world.sid)
        assert res.status_code == 503 and res.json()["detail"] == NO_AI
        assert ai.calls == []

    def test_starts_one_background_run(self, client, auth, owner, world, ai, monkeypatch):
        seen = []
        monkeypatch.setattr(whole_characters, "start_merge", lambda collection_id: seen.append(collection_id))
        res = start(client, auth, owner, world.sid)
        assert res.status_code == 202 and res.json()["status"] == "running"
        assert seen == [world.sid]

    def test_does_not_start_a_second_run_while_running(self, client, db, auth, owner, world, ai, monkeypatch):
        seen = []
        monkeypatch.setattr(whole_characters, "start_merge", lambda collection_id: seen.append(collection_id))
        start(client, auth, owner, world.sid)
        again = start(client, auth, owner, world.sid)
        assert again.status_code == 202 and again.json()["status"] == "running"
        assert seen == [world.sid]


class TestRun:
    def test_sends_candidates_with_names_counts_and_biodata(self, client, db, auth, owner, world, ai):
        world.raib_a.aliases = "Putri"
        db.commit()
        start(client, auth, owner, world.sid)
        entries = ai.calls[0]
        by_name = {e["name"]: e for e in entries}
        assert set(by_name) == {"Raib", "Seli", "Si Tanpa Bayangan"}
        assert by_name["Seli"]["count"] == 10
        assert by_name["Raib"]["aliases"] == ["Putri"]
        assert by_name["Raib"]["roles"] == ["Tokoh."]
        assert [e["id"] for e in entries] == [0, 1, 2]

    def test_candidates_are_the_name_merged_groups_sorted_by_mentions(self, client, auth, owner, world, ai):
        start(client, auth, owner, world.sid)
        assert [e["name"] for e in ai.calls[0]] == ["Raib", "Seli", "Si Tanpa Bayangan"]
        assert [e["count"] for e in ai.calls[0]] == [10, 10, 8]

    def test_limits_the_number_of_candidates(self, client, db, auth, owner, ai, monkeypatch):
        monkeypatch.setattr(whole_characters, "MAX_MERGE_ENTRIES", 3)
        a, b = ready(db, owner)
        for n in range(6):
            person(db, a, f"Orang{n}", 10 - n)
        start(client, auth, owner, series(client, auth, owner, [a, b]))
        assert [e["name"] for e in ai.calls[0]] == ["Orang0", "Orang1", "Orang2"]

    def test_applies_the_groups_the_ai_returns(self, client, db, auth, owner, world, ai):
        ai.answer = [{"ids": [entry_index_for(world, "Raib"), entry_index_for(world, "Si Tanpa Bayangan")], "name": "Raib", "description": ""}]
        res = start(client, auth, owner, world.sid)
        assert res.json()["status"] == "done" and res.json()["merged"] == 1 and res.json()["applied"] is True
        body = characters(client, auth, owner, world.sid)
        assert [c["name"] for c in body["characters"]] == ["Raib", "Seli"]
        merged = body["characters"][0]
        assert merged["mention_count"] == 18 and merged["aliases"] == "Si Tanpa Bayangan"

    def test_relations_follow_the_ai_merge(self, client, db, auth, owner, world, ai):
        relate(db, world.raib_a, world.seli_a, 1, "teman", 2)
        relate(db, world.sang_b, world.seli_b, 1, "sahabat", 3)
        before = characters(client, auth, owner, world.sid)["relations"]
        assert len(before) == 2
        ai.answer = [{"ids": [entry_index_for(world, "Raib"), entry_index_for(world, "Si Tanpa Bayangan")], "name": "Raib", "description": ""}]
        start(client, auth, owner, world.sid)
        rels = characters(client, auth, owner, world.sid)["relations"]
        assert len(rels) == 2 and {r["chapter"] for r in rels} == {1, 3}
        assert {r["type"] for r in rels} == {"teman", "sahabat"}

    def test_without_a_stored_result_nothing_changes(self, client, auth, owner, world, ai):
        assert len(characters(client, auth, owner, world.sid)["characters"]) == 3

    def test_empty_answer_still_counts_as_done(self, client, auth, owner, world, ai):
        res = start(client, auth, owner, world.sid)
        assert res.json()["status"] == "done" and res.json()["merged"] == 0 and res.json()["applied"] is True
        assert len(characters(client, auth, owner, world.sid)["characters"]) == 3

    def test_group_of_two_candidates_from_the_same_part_is_ignored(self, client, auth, owner, world, ai):
        ai.answer = [{"ids": [entry_index_for(world, "Raib"), entry_index_for(world, "Seli")], "name": "Raib", "description": ""}]
        res = start(client, auth, owner, world.sid)
        assert res.json()["merged"] == 0
        assert len(characters(client, auth, owner, world.sid)["characters"]) == 3

    def test_unknown_and_single_ids_are_ignored(self, client, auth, owner, world, ai):
        ai.answer = [
            {"ids": [entry_index_for(world, "Raib")], "name": "Raib", "description": ""},
            {"ids": [0, 99, -1], "name": "Raib", "description": ""},
        ]
        assert start(client, auth, owner, world.sid).json()["merged"] == 0

    def test_ai_failure_marks_failed_and_keeps_the_old_result(self, client, db, auth, owner, world, ai):
        ai.answer = [{"ids": [entry_index_for(world, "Raib"), entry_index_for(world, "Si Tanpa Bayangan")], "name": "Raib", "description": ""}]
        start(client, auth, owner, world.sid)
        ai.fail = True
        res = start(client, auth, owner, world.sid)
        assert res.json()["status"] == "failed"
        assert res.json()["merged"] == 1 and res.json()["applied"] is True
        assert len(characters(client, auth, owner, world.sid)["characters"]) == 2

    def test_unexpected_error_marks_failed(self, client, db, auth, owner, world, ai, monkeypatch):
        def boom(entries):
            raise RuntimeError("mati")

        monkeypatch.setattr(whole_characters.character_ai, "merge_safe", boom)
        assert start(client, auth, owner, world.sid).json()["status"] == "failed"

    def test_unknown_series_is_ignored(self, ai):
        whole_characters.run_merge(99999)

    def test_run_fails_when_a_part_lost_its_characters(self, client, db, auth, owner, world, ai):
        world.b.characters_status = None
        db.commit()
        whole_characters.run_merge(world.sid)
        assert stored(db, world.sid).characters_merge_status == "failed"
        assert ai.calls == []

    def test_no_quota_is_used(self, client, db, auth, owner, world, ai):
        start(client, auth, owner, world.sid)
        assert db.query(models.UsageQuota).count() == 0


def entry_index_for(world, name):
    return {"Raib": 0, "Seli": 1, "Si Tanpa Bayangan": 2}[name]


class TestOutdated:
    def merged(self, client, auth, owner, world, ai):
        ai.answer = [{"ids": [entry_index_for(world, "Raib"), entry_index_for(world, "Si Tanpa Bayangan")], "name": "Raib", "description": ""}]
        start(client, auth, owner, world.sid)

    def test_a_new_character_makes_the_result_outdated_and_it_is_not_applied(self, client, db, auth, owner, world, ai):
        self.merged(client, auth, owner, world, ai)
        person(db, world.b, "Baru", 2)
        body = status(client, auth, owner, world.sid).json()
        assert body["outdated"] is True and body["applied"] is False
        assert len(characters(client, auth, owner, world.sid)["characters"]) == 4

    def test_a_renamed_alias_makes_the_result_outdated(self, client, db, auth, owner, world, ai):
        self.merged(client, auth, owner, world, ai)
        world.seli_a.aliases = "Sel"
        db.commit()
        assert status(client, auth, owner, world.sid).json()["outdated"] is True

    def test_reordering_the_series_makes_the_result_outdated(self, client, db, auth, owner, world, ai):
        self.merged(client, auth, owner, world, ai)
        res = client.put(f"/collections/{world.sid}", json={"name": "Seri Uji", "document_ids": [world.b.id, world.a.id]}, headers=auth(owner))
        assert res.status_code == 200
        assert status(client, auth, owner, world.sid).json()["outdated"] is True

    def test_running_again_makes_it_current_again(self, client, db, auth, owner, world, ai):
        self.merged(client, auth, owner, world, ai)
        person(db, world.b, "Baru", 2)
        ai.answer = []
        body = start(client, auth, owner, world.sid).json()
        assert body["outdated"] is False and body["applied"] is True and body["merged"] == 0

    def test_mention_count_changes_do_not_make_it_outdated(self, client, db, auth, owner, world, ai):
        self.merged(client, auth, owner, world, ai)
        world.raib_a.mention_count = 99
        db.commit()
        assert status(client, auth, owner, world.sid).json()["outdated"] is False

    def test_a_corrupt_stored_value_is_ignored(self, client, db, auth, owner, world, ai):
        self.merged(client, auth, owner, world, ai)
        col = stored(db, world.sid)
        col.characters_merge = "bukan json"
        db.commit()
        assert len(characters(client, auth, owner, world.sid)["characters"]) == 3


class TestAiRespectsParts:
    def test_stored_group_that_now_overlaps_parts_is_skipped(self, client, db, auth, owner, world, ai):
        col = stored(db, world.sid)
        parts = whole_characters._parts(db, col)
        chars = whole_characters._load(db, parts)
        col.characters_merge = json.dumps([[world.raib_a.id, world.seli_a.id]])
        col.characters_merge_basis = whole_characters.basis(parts, chars)
        db.commit()
        assert len(characters(client, auth, owner, world.sid)["characters"]) == 3


class TestResetStale:
    def test_running_becomes_failed(self, client, db, auth, owner, world, ai):
        col = stored(db, world.sid)
        col.characters_merge_status = "running"
        db.commit()
        whole_characters.reset_stale()
        assert stored(db, world.sid).characters_merge_status == "failed"

    def test_other_states_are_untouched(self, client, db, auth, owner, world, ai):
        col = stored(db, world.sid)
        col.characters_merge_status = "done"
        db.commit()
        whole_characters.reset_stale()
        assert stored(db, world.sid).characters_merge_status == "done"


class TestAfterTheBookChanges:
    def test_deleting_a_part_does_not_break_the_page(self, client, db, auth, owner, world, ai):
        ai.answer = [{"ids": [0, 2], "name": "Raib", "description": ""}]
        start(client, auth, owner, world.sid)
        world.b.collection_id = None
        db.commit()
        res = client.get(f"/collections/{world.sid}/whole/characters", headers=auth(owner))
        assert res.status_code == 200
        assert [c["name"] for c in res.json()["characters"]] == ["Raib", "Seli"]

    def test_books_outside_the_series_are_not_sent(self, client, db, auth, owner, world, ai):
        outsider = book(db, owner, "Luar", [Z])
        outsider.characters_status = "done"
        person(db, outsider, "Orang Luar", 50)
        db.commit()
        start(client, auth, owner, world.sid)
        assert "Orang Luar" not in {e["name"] for e in ai.calls[0]}
