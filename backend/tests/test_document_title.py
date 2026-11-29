import pytest

from app.db import models


@pytest.fixture
def user(make_user):
    return make_user("free")


@pytest.fixture
def doc(make_doc, user):
    return make_doc(user, title="Judul Awal")


def rename(client, auth, user, doc_id, title):
    return client.patch(f"/documents/{doc_id}", json={"title": title}, headers=auth(user))


def stored_title(db, doc_id):
    db.expire_all()
    return db.get(models.Document, doc_id).title


class TestRenameBoundaries:
    @pytest.mark.parametrize("title", ["A", "x" * 254, "x" * 255])
    def test_titles_of_one_to_255_characters_are_accepted(self, client, db, auth, user, doc, title):
        res = rename(client, auth, user, doc.id, title)
        assert res.status_code == 200 and res.json()["title"] == title
        assert stored_title(db, doc.id) == title

    @pytest.mark.parametrize("title", ["", "   ", "\t\n", "x" * 256, "x" * 1000])
    def test_empty_or_too_long_titles_are_refused(self, client, db, auth, user, doc, title):
        assert rename(client, auth, user, doc.id, title).status_code == 422
        assert stored_title(db, doc.id) == "Judul Awal"

    def test_extra_spaces_are_tidied(self, client, auth, user, doc):
        assert rename(client, auth, user, doc.id, "  Judul    Baru  ").json()["title"] == "Judul Baru"

    def test_a_missing_title_is_refused(self, client, auth, user, doc):
        assert client.patch(f"/documents/{doc.id}", json={}, headers=auth(user)).status_code == 422

    def test_a_title_made_of_spaces_gives_the_indonesian_message(self, client, auth, user, doc):
        res = rename(client, auth, user, doc.id, "   ")
        assert any("Judul tidak boleh kosong." in str(item.get("msg", "")) for item in res.json()["detail"])


class TestRenameAccess:
    def test_login_is_required(self, client, doc):
        assert client.patch(f"/documents/{doc.id}", json={"title": "X"}).status_code == 401

    def test_another_users_book_is_not_found_and_unchanged(self, client, db, auth, make_user, doc):
        other = make_user("free")
        res = rename(client, auth, other, doc.id, "Dibajak")
        assert res.status_code == 404 and res.json()["detail"] == "Dokumen tidak ditemukan."
        assert stored_title(db, doc.id) == "Judul Awal"

    def test_an_unknown_book_is_not_found(self, client, auth, user):
        assert rename(client, auth, user, 99999, "X").status_code == 404

    def test_renaming_does_not_change_the_analysis(self, client, db, auth, user, doc):
        rating, status = doc.rating, doc.status
        rename(client, auth, user, doc.id, "Judul Baru")
        db.expire_all()
        fresh = db.get(models.Document, doc.id)
        assert (fresh.rating, fresh.status) == (rating, status)

    def test_every_tier_may_rename(self, client, auth, make_user, make_doc):
        for tier in ("free", "middle", "high"):
            owner = make_user(tier)
            book = make_doc(owner, title="Awal")
            assert rename(client, auth, owner, book.id, f"Baru {tier}").status_code == 200


class TestListAndRead:
    def test_the_list_shows_only_own_books_newest_first(self, client, auth, make_user, make_doc):
        me, other = make_user("free"), make_user("free")
        make_doc(me, title="Pertama")
        make_doc(me, title="Kedua")
        make_doc(other, title="Milik lain")
        titles = [d["title"] for d in client.get("/documents", headers=auth(me)).json()]
        assert sorted(titles) == ["Kedua", "Pertama"]

    def test_the_list_requires_login(self, client):
        assert client.get("/documents").status_code == 401

    def test_reading_someone_elses_book_is_not_found(self, client, auth, make_user, doc):
        res = client.get(f"/documents/{doc.id}", headers=auth(make_user("free")))
        assert res.status_code == 404 and res.json()["detail"] == "Dokumen tidak ditemukan."

    def test_deleting_someone_elses_book_is_not_found_and_keeps_it(self, client, db, auth, make_user, doc):
        assert client.delete(f"/documents/{doc.id}", headers=auth(make_user("free"))).status_code == 404
        assert db.query(models.Document).count() == 1

    def test_deleting_own_book_removes_it(self, client, db, auth, user, doc):
        assert client.delete(f"/documents/{doc.id}", headers=auth(user)).status_code == 204
        assert db.query(models.Document).count() == 0
        assert client.get(f"/documents/{doc.id}", headers=auth(user)).status_code == 404
