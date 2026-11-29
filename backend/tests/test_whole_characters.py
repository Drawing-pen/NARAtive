from datetime import datetime, timedelta

import pytest

from app.db import models
from app.services import images
from tests.test_whole_book import LOCKED, Z, book, series


@pytest.fixture
def owner(make_user):
    return make_user("high", expires_at=datetime.utcnow() + timedelta(days=20))


def person(db, doc, name, mentions=10, aliases=None, photo=None, biodata="Tokoh."):
    c = models.Character(document_id=doc.id, name=name, role="", biodata=biodata, mention_count=mentions, aliases=aliases, photo_path=photo)
    db.add(c)
    db.commit()
    return c


def relate(db, a, b, chapter_no, kind="teman", weight=2):
    chapter = next(c for c in a.document.chapters if c.number == chapter_no)
    db.add(models.CharacterRelation(character_a_id=a.id, character_b_id=b.id, chapter_id=chapter.id, relation_type=kind, weight=weight))
    db.commit()


def ready(db, user, titles=("A", "B"), chapters=2, characters="done"):
    docs = [book(db, user, t, [Z], chapters=chapters) for t in titles]
    for d in docs:
        d.characters_status = characters
    db.commit()
    return docs


def get(client, auth, user, sid, path="characters"):
    return client.get(f"/collections/{sid}/whole/{path}", headers=auth(user))


class TestAccess:
    @pytest.mark.parametrize("path", ["characters", "chapters", "characters/1/photo"])
    def test_login_is_required(self, client, path):
        assert client.get(f"/collections/1/whole/{path}").status_code == 401

    @pytest.mark.parametrize("tier", ["free", "middle"])
    @pytest.mark.parametrize("path", ["characters", "chapters", "characters/1/photo"])
    def test_lower_plans_are_locked(self, client, db, auth, make_user, tier, path):
        user = make_user(tier, expires_at=datetime.utcnow() + timedelta(days=5) if tier != "free" else None)
        sid = series(client, auth, user, ready(db, user))
        res = get(client, auth, user, sid, path)
        assert res.status_code == 403 and res.json()["detail"] == LOCKED

    def test_someone_elses_series_is_not_found(self, client, db, auth, owner, make_user):
        sid = series(client, auth, owner, ready(db, owner))
        other = make_user("high", expires_at=datetime.utcnow() + timedelta(days=20))
        res = get(client, auth, other, sid)
        assert res.status_code == 404 and res.json()["detail"] == "Koleksi tidak ditemukan."

    def test_unknown_series_is_not_found(self, client, auth, owner):
        assert get(client, auth, owner, 999).status_code == 404


class TestReadiness:
    def test_unfinished_part_is_reported_first(self, client, db, auth, owner):
        a, b = ready(db, owner)
        b.status = "analyzing"
        db.commit()
        res = get(client, auth, owner, series(client, auth, owner, [a, b]))
        assert res.status_code == 409
        assert res.json()["detail"] == "Buku Utuh bisa disusun setelah semua bagian selesai dianalisis. Belum selesai: B."

    @pytest.mark.parametrize("state", [None, "running", "failed"])
    def test_part_without_characters_is_listed(self, client, db, auth, owner, state):
        a, b = ready(db, owner)
        b.characters_status = state
        db.commit()
        res = get(client, auth, owner, series(client, auth, owner, [a, b]))
        assert res.status_code == 409
        assert res.json()["detail"] == "Deteksi tokoh tiap bagian dulu. Belum ada tokoh: B."

    def test_all_parts_listed_in_series_order(self, client, db, auth, owner):
        a, b = ready(db, owner, characters=None)
        res = get(client, auth, owner, series(client, auth, owner, [b, a]))
        assert res.json()["detail"] == "Deteksi tokoh tiap bagian dulu. Belum ada tokoh: B, A."

    def test_partial_counts_as_ready(self, client, db, auth, owner):
        a, b = ready(db, owner, characters="partial")
        assert get(client, auth, owner, series(client, auth, owner, [a, b])).status_code == 200

    def test_chapters_also_require_readiness(self, client, db, auth, owner):
        a, b = ready(db, owner, characters=None)
        assert get(client, auth, owner, series(client, auth, owner, [a, b]), "chapters").status_code == 409

    def test_empty_series_returns_no_characters(self, client, db, auth, owner):
        col = models.Collection(user_id=owner.id, name="Kosong")
        db.add(col)
        db.commit()
        res = get(client, auth, owner, col.id)
        assert res.status_code == 200
        assert res.json()["characters"] == [] and res.json()["relations"] == []


class TestMerge:
    def merged(self, client, db, auth, owner, build):
        a, b = ready(db, owner)
        build(a, b)
        return get(client, auth, owner, series(client, auth, owner, [a, b])).json()

    def test_same_name_across_parts_becomes_one(self, client, db, auth, owner):
        def build(a, b):
            person(db, a, "Raib", 10, biodata="Dari bagian A")
            person(db, b, "Raib", 4, biodata="Dari bagian B")

        body = self.merged(client, db, auth, owner, build)
        assert len(body["characters"]) == 1
        c = body["characters"][0]
        assert c["name"] == "Raib" and c["mention_count"] == 14 and c["biodata"] == "Dari bagian A"

    def test_name_matching_ignores_case_spaces_and_edge_punctuation(self, client, db, auth, owner):
        def build(a, b):
            person(db, a, "Raib", 3)
            person(db, b, "  raib. ", 3)

        assert len(self.merged(client, db, auth, owner, build)["characters"]) == 1

    def test_alias_links_different_names(self, client, db, auth, owner):
        def build(a, b):
            person(db, a, "Raib", 10, aliases="Si Tanpa Bayangan")
            person(db, b, "Si Tanpa Bayangan", 5)

        body = self.merged(client, db, auth, owner, build)
        assert len(body["characters"]) == 1 and body["characters"][0]["name"] == "Raib"
        assert body["characters"][0]["mention_count"] == 15

    def test_chain_of_aliases_merges_three_parts(self, client, db, auth, owner):
        a, b, c = ready(db, owner, titles=("A", "B", "C"))
        person(db, a, "Raib", 3, aliases="Putri")
        person(db, b, "Putri", 3, aliases="Ra")
        person(db, c, "Ra", 3)
        body = get(client, auth, owner, series(client, auth, owner, [a, b, c])).json()
        assert len(body["characters"]) == 1 and body["characters"][0]["mention_count"] == 9

    def test_different_names_stay_separate(self, client, db, auth, owner):
        def build(a, b):
            person(db, a, "Raib", 3)
            person(db, b, "Seli", 3)

        assert len(self.merged(client, db, auth, owner, build)["characters"]) == 2

    def test_two_characters_in_one_part_are_never_merged_directly(self, client, db, auth, owner):
        def build(a, b):
            person(db, a, "Raib", 5)
            person(db, a, "Seli", 5)

        assert len(self.merged(client, db, auth, owner, build)["characters"]) == 2

    def test_name_ambiguous_inside_a_part_is_ignored(self, client, db, auth, owner):
        def build(a, b):
            person(db, a, "Raib", 5, aliases="Kak")
            person(db, a, "Seli", 5, aliases="Kak")
            person(db, b, "Kak", 5)

        assert len(self.merged(client, db, auth, owner, build)["characters"]) == 3

    def test_name_is_the_one_with_most_mentions_and_aliases_are_united(self, client, db, auth, owner):
        def build(a, b):
            person(db, a, "Ra", 3, aliases="Raib")
            person(db, b, "Raib", 9, aliases="Putri, ra")

        c = self.merged(client, db, auth, owner, build)["characters"][0]
        assert c["name"] == "Raib" and c["aliases"] == "Putri, ra"

    def test_aliases_are_trimmed_to_255_characters(self, client, db, auth, owner):
        def build(a, b):
            person(db, a, "Raib", 3, aliases=", ".join(f"Nama{i:03d}" for i in range(30)))
            person(db, b, "Raib", 3, aliases=", ".join(f"Lain{i:03d}" for i in range(30)))

        assert len(self.merged(client, db, auth, owner, build)["characters"][0]["aliases"]) <= 255

    def test_no_aliases_gives_null(self, client, db, auth, owner):
        body = self.merged(client, db, auth, owner, lambda a, b: person(db, a, "Raib", 3))
        assert body["characters"][0]["aliases"] is None

    def test_sorted_by_total_mentions(self, client, db, auth, owner):
        def build(a, b):
            person(db, a, "Kecil", 2)
            person(db, a, "Besar", 8)
            person(db, b, "Kecil", 20)

        names = [c["name"] for c in self.merged(client, db, auth, owner, build)["characters"]]
        assert names == ["Kecil", "Besar"]

    def test_status_is_done_without_progress(self, client, db, auth, owner):
        body = self.merged(client, db, auth, owner, lambda a, b: None)
        assert body["status"] == "done" and body["progress"] is None


class TestRelations:
    def test_chapters_are_offset_by_previous_parts(self, client, db, auth, owner):
        a, b = ready(db, owner)
        ra, sa = person(db, a, "Raib", 5), person(db, a, "Seli", 5)
        rb, sb = person(db, b, "Raib", 5), person(db, b, "Seli", 5)
        relate(db, ra, sa, 2, "teman", 3)
        relate(db, rb, sb, 1, "teman", 4)
        rels = get(client, auth, owner, series(client, auth, owner, [a, b])).json()["relations"]
        assert [(r["chapter"], r["weight"]) for r in rels] == [(2, 3), (3, 4)]

    def test_same_pair_in_same_global_chapter_is_summed_with_best_type(self, client, db, auth, owner):
        a, b = ready(db, owner)
        r1, r2 = person(db, a, "Raib", 5, aliases="Ra"), person(db, a, "Seli", 5)
        s1 = person(db, a, "Seli Kecil", 5, aliases="Sel")
        person(db, b, "Seli", 1, aliases="Seli Kecil")
        relate(db, r1, r2, 1, "kenalan", 2)
        relate(db, r1, s1, 1, "sahabat", 3)
        body = get(client, auth, owner, series(client, auth, owner, [a, b])).json()
        assert len(body["characters"]) == 2
        assert len(body["relations"]) == 1
        rel = body["relations"][0]
        assert rel["weight"] == 5 and rel["type"] == "sahabat" and rel["chapter"] == 1

    def test_self_relation_after_merge_is_dropped(self, client, db, auth, owner):
        a, b = ready(db, owner)
        x, y = person(db, a, "Raib", 5), person(db, a, "Seli", 5)
        person(db, b, "Raib", 3, aliases="Seli")
        relate(db, x, y, 1, "teman", 2)
        body = get(client, auth, owner, series(client, auth, owner, [a, b])).json()
        assert len(body["characters"]) == 1
        assert body["relations"] == []

    def test_relations_use_merged_ids_and_are_ordered(self, client, db, auth, owner):
        a, b = ready(db, owner)
        ra, sa = person(db, a, "Raib", 5), person(db, a, "Seli", 5)
        rb, sb = person(db, b, "Raib", 5), person(db, b, "Seli", 5)
        relate(db, sa, ra, 1)
        relate(db, sb, rb, 2)
        body = get(client, auth, owner, series(client, auth, owner, [a, b])).json()
        ids = {c["id"] for c in body["characters"]}
        assert len(body["relations"]) == 2
        assert all(r["a"] in ids and r["b"] in ids and r["a"] < r["b"] for r in body["relations"])
        assert [r["chapter"] for r in body["relations"]] == [1, 4]

    def test_part_order_decides_global_numbers(self, client, db, auth, owner):
        a, b = ready(db, owner)
        rb, sb = person(db, b, "Raib", 5), person(db, b, "Seli", 5)
        relate(db, rb, sb, 1)
        rels = get(client, auth, owner, series(client, auth, owner, [b, a])).json()["relations"]
        assert [r["chapter"] for r in rels] == [1]
        rels = get(client, auth, owner, series(client, auth, owner, [a, b], name="Seri Lain")).json()["relations"]
        assert [r["chapter"] for r in rels] == [3]


class TestChapters:
    def test_global_numbers_follow_series_order(self, client, db, auth, owner):
        a = book(db, owner, "A", [Z], chapters=2)
        b = book(db, owner, "B", [Z], chapters=3)
        for d in (a, b):
            d.characters_status = "done"
        db.commit()
        res = get(client, auth, owner, series(client, auth, owner, [b, a]), "chapters")
        assert res.status_code == 200
        assert [c["number"] for c in res.json()] == [1, 2, 3, 4, 5]
        assert set(res.json()[0]) == {"number", "title"}


class TestPhoto:
    def test_photo_of_a_character_in_the_series(self, client, db, auth, owner, monkeypatch):
        a, b = ready(db, owner)
        monkeypatch.setattr(images, "load", lambda path: (b"FOTO", "image/png"))
        person(db, a, "Raib", 5)
        c = person(db, b, "Raib", 5, photo="x.png")
        sid = series(client, auth, owner, [a, b])
        merged = get(client, auth, owner, sid).json()["characters"][0]
        assert merged["has_photo"] is True and merged["id"] == c.id
        res = get(client, auth, owner, sid, f"characters/{c.id}/photo")
        assert res.status_code == 200 and res.content == b"FOTO"

    def test_character_from_other_series_is_not_found(self, client, db, auth, owner):
        a, b = ready(db, owner)
        outsider = book(db, owner, "C", [Z])
        c = person(db, outsider, "Orang", 5, photo="x.png")
        sid = series(client, auth, owner, [a, b])
        assert get(client, auth, owner, sid, f"characters/{c.id}/photo").status_code == 404

    def test_character_without_photo_is_not_found(self, client, db, auth, owner):
        a, b = ready(db, owner)
        c = person(db, a, "Raib", 5)
        res = get(client, auth, owner, series(client, auth, owner, [a, b]), f"characters/{c.id}/photo")
        assert res.status_code == 404 and res.json()["detail"] == "Tokoh tidak ditemukan."

    def test_unknown_character_is_not_found(self, client, db, auth, owner):
        a, b = ready(db, owner)
        assert get(client, auth, owner, series(client, auth, owner, [a, b]), "characters/9999/photo").status_code == 404
