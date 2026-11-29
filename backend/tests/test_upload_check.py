import os

import pytest

from app.api.routers import documents
from app.core.config import settings
from app.db import models
from tests.builders import encrypted_pdf, make_epub, make_pdf, make_scanned_pdf, prose

PDF = "application/pdf"


@pytest.fixture(autouse=True)
def environment(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    monkeypatch.setattr(documents, "analysis_ready", lambda: True)
    monkeypatch.setattr(documents, "enqueue", lambda doc_id: None)
    monkeypatch.setattr(settings, "ocr_confirm_pages", 3)
    monkeypatch.setattr(settings, "ocr_split_pages", 6)
    monkeypatch.setattr(settings, "ocr_max_pages", 10)
    monkeypatch.setattr(settings, "max_upload_mb", 500)
    return tmp_path


@pytest.fixture
def owner(make_user):
    return make_user("free")


def scans(count):
    return make_scanned_pdf([f"halaman {n}" for n in range(count)])


def check(client, auth, user, data, name="Buku.pdf", mime=PDF):
    return client.post("/documents/check", files={"file": (name, data, mime)}, headers=auth(user))


class TestAccess:
    def test_login_is_required(self, client):
        res = client.post("/documents/check", files={"file": ("Buku.pdf", scans(1), PDF)})
        assert res.status_code == 401

    def test_a_wrong_format_is_refused_like_an_upload(self, client, auth, owner):
        res = check(client, auth, owner, b"abc", "Catatan.txt", "text/plain")
        assert res.status_code == 400
        assert res.json()["detail"] == "Format file tidak didukung. Unggah file berformat PDF atau EPUB."

    def test_a_wrong_media_type_is_refused(self, client, auth, owner):
        assert check(client, auth, owner, scans(1), "Buku.pdf", "text/plain").status_code == 400

    def test_an_oversized_file_is_refused_like_an_upload(self, client, auth, owner, monkeypatch):
        monkeypatch.setattr(settings, "max_upload_mb", 0)
        res = check(client, auth, owner, scans(1))
        assert res.status_code == 413 and "maksimal 0 MB" in res.json()["detail"]

    def test_it_does_not_need_the_analysis_service(self, client, auth, owner, monkeypatch):
        monkeypatch.setattr(documents, "analysis_ready", lambda: False)
        assert check(client, auth, owner, scans(1)).status_code == 200

    def test_an_unreadable_pdf_is_refused(self, client, auth, owner):
        res = check(client, auth, owner, b"%PDF-bukan pdf sungguhan")
        assert res.status_code == 400 and "tidak dapat dibuka" in res.json()["detail"]

    def test_a_locked_pdf_is_refused(self, client, auth, owner):
        assert check(client, auth, owner, encrypted_pdf()).status_code == 400


class TestLevels:
    def test_a_text_pdf_needs_nothing_special(self, client, auth, owner):
        res = check(client, auth, owner, make_pdf([prose(3, n) for n in range(5)]))
        assert res.status_code == 200
        assert res.json() == {"kind": "pdf", "page_count": 5, "ocr_pages": 0, "estimated_minutes": 0, "level": "ok", "message": ""}

    def test_an_epub_is_always_ok(self, client, auth, owner):
        epub = make_epub([("a.xhtml", f"<h1>Bab</h1><p>{prose(3)}</p>")])
        res = check(client, auth, owner, epub, "Novel.epub", "application/epub+zip")
        assert res.json()["kind"] == "epub" and res.json()["level"] == "ok" and res.json()["ocr_pages"] == 0

    def test_just_below_the_confirm_threshold_is_ok(self, client, auth, owner):
        body = check(client, auth, owner, scans(2)).json()
        assert body["level"] == "ok" and body["ocr_pages"] == 2 and body["message"] == ""

    def test_exactly_the_confirm_threshold_asks_for_confirmation(self, client, auth, owner):
        body = check(client, auth, owner, scans(3)).json()
        assert body["level"] == "confirm" and body["ocr_pages"] == 3 and body["page_count"] == 3

    def test_just_below_the_split_threshold_still_asks_only_for_confirmation(self, client, auth, owner):
        assert check(client, auth, owner, scans(5)).json()["level"] == "confirm"

    def test_exactly_the_split_threshold_recommends_splitting(self, client, auth, owner):
        assert check(client, auth, owner, scans(6)).json()["level"] == "split"

    def test_above_the_page_limit_is_refused_with_the_upload_message(self, client, auth, owner):
        res = check(client, auth, owner, scans(11))
        assert res.status_code == 400
        assert res.json()["detail"] == (
            "Berkas ini punya 11 halaman yang harus dibaca khusus, melebihi batas 10 halaman per berkas. "
            "Pecah menjadi beberapa berkas yang lebih pendek lalu kelompokkan sebagai seri."
        )

    def test_exactly_the_page_limit_is_allowed(self, client, auth, owner):
        assert check(client, auth, owner, scans(10)).json()["level"] == "split"

    def test_a_zero_limit_means_no_limit(self, client, auth, owner, monkeypatch):
        monkeypatch.setattr(settings, "ocr_max_pages", 0)
        assert check(client, auth, owner, scans(8)).json()["level"] == "split"

    def test_with_special_reading_switched_off_nothing_is_counted(self, client, auth, owner, monkeypatch):
        monkeypatch.setattr(settings, "ocr_enabled", False)
        body = check(client, auth, owner, scans(8)).json()
        assert body["ocr_pages"] == 0 and body["level"] == "ok"

    def test_default_thresholds_are_fifty_and_one_hundred(self):
        from app.core.config import Settings

        fresh = Settings(_env_file=None)
        assert (fresh.ocr_confirm_pages, fresh.ocr_split_pages) == (50, 100)


class TestEstimate:
    def test_minutes_are_rounded_up_from_seconds_per_page(self, client, auth, owner, monkeypatch):
        monkeypatch.setattr(settings, "ocr_seconds_per_page", 30.0)
        assert check(client, auth, owner, scans(3)).json()["estimated_minutes"] == 2
        assert check(client, auth, owner, scans(4)).json()["estimated_minutes"] == 2
        assert check(client, auth, owner, scans(5)).json()["estimated_minutes"] == 3

    def test_a_single_page_is_at_least_one_minute(self, client, auth, owner):
        assert check(client, auth, owner, scans(1)).json()["estimated_minutes"] == 1

    def test_no_special_pages_means_no_estimate(self, client, auth, owner):
        assert check(client, auth, owner, make_pdf([prose(3)])).json()["estimated_minutes"] == 0

    def test_default_speed_is_one_point_eight_seconds_per_page(self):
        from app.core.config import Settings

        assert Settings(_env_file=None).ocr_seconds_per_page == 1.8


class TestMessages:
    def test_confirm_message_gives_the_count_and_the_time(self, client, auth, owner, monkeypatch):
        monkeypatch.setattr(settings, "ocr_seconds_per_page", 60.0)
        message = check(client, auth, owner, scans(4)).json()["message"]
        assert "4 halaman" in message and "sekitar 4 menit" in message and message.endswith("Lanjutkan?")

    def test_split_message_recommends_splitting_and_series(self, client, auth, owner):
        message = check(client, auth, owner, scans(7)).json()["message"]
        assert "7 halaman" in message and "memecahnya" in message and "di bawah 6 halaman" in message
        assert "seri" in message and "Buku Utuh" in message

    @pytest.mark.parametrize("count", [3, 7])
    def test_messages_use_no_technical_words(self, client, auth, owner, count):
        text = check(client, auth, owner, scans(count)).json()["message"].lower()
        assert not any(word in text for word in ("ocr", "scan", "gambar", "tesseract"))


class TestNoSideEffects:
    def test_nothing_is_stored_or_counted(self, client, db, auth, owner, environment):
        check(client, auth, owner, scans(7))
        db.expire_all()
        assert db.query(models.Document).count() == 0
        assert db.query(models.UsageQuota).count() == 0
        assert os.listdir(environment) == []

    def test_the_same_file_can_be_uploaded_afterwards(self, client, db, auth, owner, monkeypatch):
        from app.services import reader_jobs

        monkeypatch.setattr(reader_jobs, "enqueue_read", lambda doc_id: None)
        data = scans(4)
        assert check(client, auth, owner, data).json()["level"] == "confirm"
        res = client.post("/documents", files={"file": ("Buku.pdf", data, PDF)}, headers=auth(owner))
        assert res.status_code == 201

    def test_the_upload_limit_message_is_the_same_as_the_check_message(self, client, auth, owner):
        data = scans(11)
        assert check(client, auth, owner, data).json()["detail"] == client.post("/documents", files={"file": ("Buku.pdf", data, PDF)}, headers=auth(owner)).json()["detail"]
