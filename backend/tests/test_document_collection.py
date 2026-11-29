from datetime import datetime, timedelta

import pytest

from tests.test_whole_book import Z, book, series


@pytest.fixture
def owner(make_user):
    return make_user("high", expires_at=datetime.utcnow() + timedelta(days=20))


class TestCollectionId:
    def test_book_in_a_series_reports_the_series(self, client, db, auth, owner):
        a, b = book(db, owner, "A", [Z]), book(db, owner, "B", [Z])
        sid = series(client, auth, owner, [a, b])
        for doc in (a, b):
            res = client.get(f"/documents/{doc.id}", headers=auth(owner))
            assert res.status_code == 200 and res.json()["collection_id"] == sid

    def test_book_outside_any_series_has_none(self, client, db, auth, owner):
        doc = book(db, owner, "Sendiri", [Z])
        assert client.get(f"/documents/{doc.id}", headers=auth(owner)).json()["collection_id"] is None

    def test_removed_book_loses_the_series(self, client, db, auth, owner):
        a, b, c = book(db, owner, "A", [Z]), book(db, owner, "B", [Z]), book(db, owner, "C", [Z])
        sid = series(client, auth, owner, [a, b, c])
        res = client.put(f"/collections/{sid}", json={"name": "Seri Uji", "document_ids": [a.id, c.id]}, headers=auth(owner))
        assert res.status_code == 200
        assert client.get(f"/documents/{b.id}", headers=auth(owner)).json()["collection_id"] is None
        assert client.get(f"/documents/{a.id}", headers=auth(owner)).json()["collection_id"] == sid

    def test_listing_includes_the_series(self, client, db, auth, owner):
        a, b = book(db, owner, "A", [Z]), book(db, owner, "B", [Z])
        sid = series(client, auth, owner, [a, b])
        listed = {d["id"]: d["collection_id"] for d in client.get("/documents", headers=auth(owner)).json()}
        assert listed[a.id] == sid and listed[b.id] == sid
