import hashlib
import os
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest

from app.core.config import settings
from app.db import models
from app.extraction import ocr
from tests.builders import make_pdf, make_scanned_pdf, prose
from tests.test_pdf_reading import environment, leftovers, owner, queued_reads, upload  # noqa: F401

TSV_HEAD = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"


def row(conf, text="kata"):
    return f"5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t{conf}\t{text}\n"


def tag(png):
    return hashlib.md5(png).hexdigest()[:8]


GOOD_TSV = TSV_HEAD + "".join(row(90 + i % 5, f"kata{i}") for i in range(20))
WORDS_AND_CONFIDENCE = (sum(90 + i % 5 for i in range(20)) / 20, 20)


@pytest.fixture
def cli(monkeypatch):
    state = SimpleNamespace(runs=[], returncode=0, tsv=GOOD_TSV, raises=None, delay=0.0, write=True, active=0, peak=0, lock=threading.Lock(), fail_on=set())

    def run(command, **kwargs):
        with state.lock:
            state.runs.append((command, kwargs))
            number = len(state.runs)
            state.active += 1
            state.peak = max(state.peak, state.active)
        try:
            if state.delay:
                time.sleep(state.delay)
            if number in state.fail_on:
                raise subprocess.TimeoutExpired(command, 1)
            if state.raises is not None:
                raise state.raises
            base = command[command.index("stdin") + 1]
            if state.returncode == 0 and state.write:
                Path(base + ".pdf").write_bytes(make_pdf([f"Hasil{tag(kwargs['input'])} " + prose(3, number)]))
                Path(base + ".tsv").write_text(state.tsv, encoding="utf-8")
            return SimpleNamespace(returncode=state.returncode, stdout=b"", stderr=b"galat")
        finally:
            with state.lock:
                state.active -= 1

    monkeypatch.setattr(ocr, "tesseract_binary", lambda: "/x/tesseract")
    monkeypatch.setattr(ocr, "usable_languages", lambda: "ind+eng")
    monkeypatch.setattr(ocr, "tessdata_dir", lambda: "/data")
    monkeypatch.setattr(ocr, "_is_posix", lambda: False)
    monkeypatch.setattr(ocr.subprocess, "run", run)
    monkeypatch.setattr(settings, "ocr_threads", 1)
    monkeypatch.setattr(settings, "ocr_nice", 10)
    monkeypatch.setattr(settings, "ocr_workers", 1)
    monkeypatch.delenv("OMP_THREAD_LIMIT", raising=False)

    def forbidden(page):
        raise AssertionError("OCR dalam proses tidak boleh dipakai bila CLI berhasil")

    monkeypatch.setattr(ocr, "recognize", forbidden)
    monkeypatch.setattr(ocr, "measure", forbidden)
    return state


@pytest.fixture
def scan():
    with pymupdf.open(stream=make_scanned_pdf(["halaman satu"]), filetype="pdf") as doc:
        yield doc[0]


def source(tmp_path, pages):
    path = tmp_path / "sumber.pdf"
    path.write_bytes(make_scanned_pdf(pages))
    return str(path)


class TestOneCommandPerPage:
    def test_the_page_is_read_with_a_single_command(self, cli, scan):
        ocr.read_tesseract(scan)
        assert len(cli.runs) == 1

    def test_the_command_asks_for_a_pdf_and_a_tsv_from_one_run(self, cli, scan):
        ocr.read_tesseract(scan)
        command, kwargs = cli.runs[0]
        base = command[2]
        assert command == ["/x/tesseract", "stdin", base, "-l", "ind+eng", "--dpi", str(settings.ocr_dpi), "--tessdata-dir", "/data", "pdf", "tsv"]
        assert kwargs["input"][:4] == b"\x89PNG" and kwargs["timeout"] == settings.ocr_timeout and kwargs["capture_output"] is True

    def test_the_tessdata_folder_is_left_out_when_unknown(self, cli, scan, monkeypatch):
        monkeypatch.setattr(ocr, "tessdata_dir", lambda: None)
        ocr.read_tesseract(scan)
        assert "--tessdata-dir" not in cli.runs[0][0] and cli.runs[0][0][-2:] == ["pdf", "tsv"]

    def test_the_result_carries_the_text_layer_and_the_confidence(self, cli, scan):
        read = ocr.read_tesseract(scan)
        assert (read.confidence, read.words) == WORDS_AND_CONFIDENCE
        with pymupdf.open("pdf", read.pdf) as doc:
            assert "Hasil" + tag(cli.runs[0][1]["input"]) in doc[0].get_text("text")

    def test_the_in_process_engine_is_not_used(self, cli, scan):
        ocr.read_tesseract(scan)

    def test_the_temporary_folder_is_removed(self, cli, scan):
        ocr.read_tesseract(scan)
        assert not os.path.exists(os.path.dirname(cli.runs[0][0][2]))

    def test_the_temporary_folder_is_removed_when_the_command_fails_too(self, cli, scan):
        cli.raises = subprocess.TimeoutExpired("x", 1)
        with pytest.raises(subprocess.TimeoutExpired):
            ocr.read_tesseract(scan)
        assert not os.path.exists(os.path.dirname(cli.runs[0][0][2]))

    def test_a_page_without_words_has_no_confidence(self, cli, scan):
        cli.tsv = TSV_HEAD
        read = ocr.read_tesseract(scan)
        assert (read.confidence, read.words) == (None, 0) and read.low is False

    def test_a_confident_page_is_not_low_and_a_doubtful_one_is(self, cli, scan):
        assert ocr.read_tesseract(scan).low is False
        cli.tsv = TSV_HEAD + "".join(row(40, f"k{i}") for i in range(20))
        assert ocr.read_tesseract(scan).low is True


class TestLoadLimits:
    def test_the_subprocess_is_limited_to_the_configured_threads(self, cli, scan, monkeypatch):
        monkeypatch.setattr(settings, "ocr_threads", 2)
        ocr.read_tesseract(scan)
        assert cli.runs[0][1]["env"]["OMP_THREAD_LIMIT"] == "2"

    def test_one_thread_is_the_default(self):
        from app.core.config import Settings

        assert Settings(_env_file=None).ocr_threads == 1

    def test_zero_means_no_limit(self, cli, scan, monkeypatch):
        monkeypatch.setattr(settings, "ocr_threads", 0)
        ocr.read_tesseract(scan)
        assert "OMP_THREAD_LIMIT" not in cli.runs[0][1]["env"]

    def test_the_rest_of_the_environment_is_kept(self, cli, scan, monkeypatch):
        monkeypatch.setenv("TESSDATA_PREFIX", "/lain")
        ocr.read_tesseract(scan)
        assert cli.runs[0][1]["env"]["TESSDATA_PREFIX"] == "/lain"

    def test_the_server_environment_itself_is_not_changed(self, cli, scan):
        ocr.read_tesseract(scan)
        assert "OMP_THREAD_LIMIT" not in os.environ

    def test_the_command_is_run_at_a_lower_priority_on_linux(self, cli, scan, monkeypatch):
        monkeypatch.setattr(ocr, "_is_posix", lambda: True)
        monkeypatch.setattr(ocr.shutil, "which", lambda name: "/usr/bin/nice" if name == "nice" else None)
        ocr.read_tesseract(scan)
        assert cli.runs[0][0][:4] == ["/usr/bin/nice", "-n", "10", "/x/tesseract"]

    def test_the_priority_can_be_switched_off(self, cli, scan, monkeypatch):
        monkeypatch.setattr(ocr, "_is_posix", lambda: True)
        monkeypatch.setattr(ocr.shutil, "which", lambda name: "/usr/bin/nice")
        monkeypatch.setattr(settings, "ocr_nice", 0)
        ocr.read_tesseract(scan)
        assert cli.runs[0][0][0] == "/x/tesseract"

    def test_no_priority_change_on_windows_or_without_the_nice_tool(self, cli, scan, monkeypatch):
        monkeypatch.setattr(ocr.shutil, "which", lambda name: "/usr/bin/nice")
        ocr.read_tesseract(scan)
        assert cli.runs[0][0][0] == "/x/tesseract"
        monkeypatch.setattr(ocr, "_is_posix", lambda: True)
        monkeypatch.setattr(ocr.shutil, "which", lambda name: None)
        ocr.read_tesseract(scan)
        assert cli.runs[1][0][0] == "/x/tesseract"

    def test_the_defaults_are_conservative(self):
        from app.core.config import Settings

        fresh = Settings(_env_file=None)
        assert (fresh.ocr_nice, fresh.ocr_workers, fresh.ocr_max_pages) == (10, 1, 500)


class TestFallback:
    @pytest.fixture
    def old_way(self, monkeypatch):
        seen = []
        monkeypatch.setattr(ocr, "recognize", lambda page: seen.append("recognize") or make_pdf(["Cadangan " + prose(2)]))
        monkeypatch.setattr(ocr, "measure", lambda page: seen.append("measure") or (88.0, 33))
        return seen

    def test_without_the_binary_the_old_way_is_used_and_nothing_is_run(self, cli, scan, old_way, monkeypatch):
        monkeypatch.setattr(ocr, "tesseract_binary", lambda: None)
        read = ocr.read_tesseract(scan)
        assert old_way == ["recognize", "measure"] and cli.runs == [] and (read.confidence, read.words) == (88.0, 33)

    def test_without_a_language_pack_the_old_way_is_used(self, cli, scan, old_way, monkeypatch):
        monkeypatch.setattr(ocr, "usable_languages", lambda: "")
        ocr.read_tesseract(scan)
        assert old_way == ["recognize", "measure"] and cli.runs == []

    def test_a_failing_command_falls_back_to_the_old_way(self, cli, scan, old_way):
        cli.returncode = 1
        read = ocr.read_tesseract(scan)
        assert len(cli.runs) == 1 and old_way == ["recognize", "measure"] and read.words == 33

    def test_a_command_that_wrote_no_files_falls_back_too(self, cli, scan, old_way):
        cli.write = False
        ocr.read_tesseract(scan)
        assert old_way == ["recognize", "measure"]

    def test_a_timeout_is_not_swallowed(self, cli, scan, old_way):
        cli.raises = subprocess.TimeoutExpired("x", 1)
        with pytest.raises(subprocess.TimeoutExpired):
            ocr.read_tesseract(scan)
        assert old_way == []


class TestPreparing:
    def test_every_scanned_page_costs_one_command(self, cli, tmp_path):
        done = []
        result = ocr.prepare_pdf(source(tmp_path, ["a", "b", "c", "d"]), str(tmp_path / "kerja.pdf"), on_page=done.append)
        assert len(cli.runs) == 4 and result.ocr_pages == 4 and result.skipped == 0 and done == [1, 2, 3, 4]

    def test_pages_that_already_have_text_cost_nothing(self, cli, tmp_path):
        with pymupdf.open() as doc:
            doc.insert_pdf(pymupdf.open(stream=make_pdf([prose(3, 1)]), filetype="pdf"))
            doc.insert_pdf(pymupdf.open(stream=make_scanned_pdf(["x"]), filetype="pdf"))
            doc.insert_pdf(pymupdf.open(stream=make_pdf([prose(3, 2)]), filetype="pdf"))
            path = str(tmp_path / "campur.pdf")
            doc.save(path)
        result = ocr.prepare_pdf(path, str(tmp_path / "kerja.pdf"))
        assert len(cli.runs) == 1 and result.ocr_pages == 1 and result.pages == 3

    def test_the_working_file_holds_the_recognised_text(self, cli, tmp_path):
        work = str(tmp_path / "kerja.pdf")
        ocr.prepare_pdf(source(tmp_path, ["a", "b"]), work)
        with pymupdf.open(source(tmp_path, ["a", "b"])) as original:
            expected = ["Hasil" + tag(ocr.render_png(original[i])) for i in range(2)]
        with pymupdf.open(work) as doc:
            assert [expected[i] in doc[i].get_text("text") for i in range(2)] == [True, True]

    def test_low_confidence_pages_are_counted_from_the_same_run(self, cli, tmp_path):
        cli.tsv = TSV_HEAD + "".join(row(30, f"k{i}") for i in range(20))
        result = ocr.prepare_pdf(source(tmp_path, ["a", "b"]), str(tmp_path / "kerja.pdf"))
        assert result.low_confidence_pages == 2 and len(cli.runs) == 2

    def test_a_page_that_times_out_is_skipped_and_the_rest_continue(self, cli, tmp_path):
        cli.fail_on = {2}
        done = []
        result = ocr.prepare_pdf(source(tmp_path, ["a", "b", "c"]), str(tmp_path / "kerja.pdf"), on_page=done.append)
        assert result.skipped == 1 and result.ocr_pages == 2 and done == [1, 2, 3]

    def test_stopping_is_honoured_between_pages(self, cli, tmp_path):
        result = ocr.prepare_pdf(source(tmp_path, ["a", "b", "c"]), str(tmp_path / "kerja.pdf"), should_stop=lambda: len(cli.runs) >= 1)
        assert result.stopped is True and len(cli.runs) == 1


class TestWorkers:
    def pages(self, tmp_path, count, workers, monkeypatch, delay=0.0):
        monkeypatch.setattr(settings, "ocr_workers", workers)
        done = []
        result = ocr.prepare_pdf(source(tmp_path, [f"halaman {n}" for n in range(count)]), str(tmp_path / f"kerja{workers}.pdf"), on_page=done.append)
        return result, done

    def test_one_worker_never_runs_two_commands_at_once(self, cli, tmp_path, monkeypatch):
        cli.delay = 0.03
        self.pages(tmp_path, 4, 1, monkeypatch)
        assert cli.peak == 1

    def test_several_workers_run_commands_at_the_same_time(self, cli, tmp_path, monkeypatch):
        cli.delay = 0.05
        self.pages(tmp_path, 6, 3, monkeypatch)
        assert 2 <= cli.peak <= 3

    def test_progress_still_rises_one_page_at_a_time_in_order(self, cli, tmp_path, monkeypatch):
        cli.delay = 0.02
        result, done = self.pages(tmp_path, 7, 3, monkeypatch)
        assert done == list(range(1, 8)) and result.ocr_pages == 7

    def test_the_pages_keep_their_own_results_whatever_the_worker_count(self, cli, tmp_path, monkeypatch):
        cli.delay = 0.01
        result, _ = self.pages(tmp_path, 5, 3, monkeypatch)
        with pymupdf.open(str(tmp_path / "sumber.pdf")) as original:
            expected = ["Hasil" + tag(ocr.render_png(original[i])) for i in range(5)]
        with pymupdf.open(str(tmp_path / "kerja3.pdf")) as doc:
            found = [doc[i].get_text("text").split()[0] for i in range(5)]
        assert found == expected and result.pages == 5

    def test_the_statistics_match_a_single_worker(self, cli, tmp_path, monkeypatch):
        one, _ = self.pages(tmp_path, 5, 1, monkeypatch)
        many, _ = self.pages(tmp_path, 5, 4, monkeypatch)
        assert (many.ocr_pages, many.skipped, many.low_confidence_pages) == (one.ocr_pages, one.skipped, one.low_confidence_pages)

    def test_a_failed_page_is_skipped_with_several_workers_too(self, cli, tmp_path, monkeypatch):
        cli.fail_on = {2}
        result, done = self.pages(tmp_path, 4, 3, monkeypatch)
        assert result.skipped == 1 and result.ocr_pages == 3 and done == [1, 2, 3, 4]

    def test_at_most_two_pages_per_worker_are_prepared_ahead(self, cli, tmp_path, monkeypatch):
        cli.delay = 0.05
        rendered = []
        real = ocr.render_png
        monkeypatch.setattr(ocr, "render_png", lambda page: rendered.append(page.number) or real(page))
        monkeypatch.setattr(settings, "ocr_workers", 2)
        done = []
        ocr.prepare_pdf(source(tmp_path, [f"h{n}" for n in range(10)]), str(tmp_path / "kerja.pdf"), on_page=lambda n: done.append((n, len(rendered))))
        assert all(rendered_count - n <= 2 * 2 + 1 for n, rendered_count in done)

    def test_without_the_binary_workers_fall_back_to_reading_in_turn(self, cli, tmp_path, monkeypatch):
        monkeypatch.setattr(ocr, "tesseract_binary", lambda: None)
        seen = []
        monkeypatch.setattr(ocr, "recognize", lambda page: seen.append(threading.current_thread().name) or make_pdf([prose(2, page.number)]))
        monkeypatch.setattr(ocr, "measure", lambda page: (90.0, 40))
        monkeypatch.setattr(settings, "ocr_workers", 3)
        result = ocr.prepare_pdf(source(tmp_path, ["a", "b", "c"]), str(tmp_path / "kerja.pdf"))
        assert result.ocr_pages == 3 and set(seen) == {threading.current_thread().name}

    def test_the_default_is_a_single_worker(self):
        from app.core.config import Settings

        assert Settings(_env_file=None).ocr_workers == 1


class TestPageCount:
    def test_a_text_pdf_has_no_pages_to_read_specially(self):
        with pymupdf.open(stream=make_pdf([prose(3, n) for n in range(5)]), filetype="pdf") as pdf:
            assert ocr.count_pages_needing_ocr(pdf) == 0

    def test_a_scan_counts_every_page(self):
        with pymupdf.open(stream=make_scanned_pdf(["a"] * 4), filetype="pdf") as pdf:
            assert ocr.count_pages_needing_ocr(pdf) == 4

    def test_a_mixed_pdf_counts_only_the_pages_without_text(self):
        with pymupdf.open() as doc:
            doc.insert_pdf(pymupdf.open(stream=make_scanned_pdf(["a", "b", "c"]), filetype="pdf"))
            doc.insert_pdf(pymupdf.open(stream=make_pdf([prose(3, 1), prose(3, 2)]), filetype="pdf"))
            assert ocr.count_pages_needing_ocr(doc) == 3


class TestPageLimitOnUpload:
    def scans(self, count):
        return make_scanned_pdf(["halaman"] * count)

    def test_the_default_limit_is_five_hundred(self):
        from app.core.config import Settings

        assert Settings(_env_file=None).ocr_max_pages == 500

    def test_exactly_at_the_limit_is_accepted(self, client, auth, owner, queued_reads, monkeypatch):
        monkeypatch.setattr(settings, "ocr_max_pages", 3)
        res = upload(client, auth, owner, self.scans(3))
        assert res.status_code == 201 and res.json()["status"] == "reading" and len(queued_reads) == 1

    def test_one_page_over_the_limit_is_refused_politely_with_the_real_count(self, client, db, auth, owner, queued_reads, monkeypatch):
        monkeypatch.setattr(settings, "ocr_max_pages", 3)
        res = upload(client, auth, owner, self.scans(7))
        assert res.status_code == 400
        assert res.json()["detail"] == (
            "Berkas ini punya 7 halaman yang harus dibaca khusus, melebihi batas 3 halaman per berkas. "
            "Pecah menjadi beberapa berkas yang lebih pendek lalu kelompokkan sebagai seri."
        )

    def test_a_refusal_leaves_nothing_behind(self, client, db, auth, owner, queued_reads, monkeypatch):
        monkeypatch.setattr(settings, "ocr_max_pages", 3)
        upload(client, auth, owner, self.scans(4))
        db.expire_all()
        assert db.query(models.Document).count() == 0 and queued_reads == [] and leftovers() == []
        assert db.query(models.UsageQuota).count() == 0

    def test_the_message_uses_no_technical_words(self, client, auth, owner, queued_reads, monkeypatch):
        monkeypatch.setattr(settings, "ocr_max_pages", 1)
        text = upload(client, auth, owner, self.scans(2)).json()["detail"].lower()
        assert not any(word in text for word in ("ocr", "scan", "gambar", "tesseract"))

    def test_zero_means_no_limit(self, client, auth, owner, queued_reads, monkeypatch):
        monkeypatch.setattr(settings, "ocr_max_pages", 0)
        assert upload(client, auth, owner, self.scans(6)).status_code == 201

    def test_a_text_pdf_is_not_affected(self, client, auth, owner, queued_reads, monkeypatch):
        monkeypatch.setattr(settings, "ocr_max_pages", 1)
        assert upload(client, auth, owner, make_pdf([prose(3, n) for n in range(6)])).status_code == 201

    def test_a_mostly_text_pdf_only_counts_the_pages_that_need_reading(self, client, auth, owner, queued_reads, monkeypatch):
        with pymupdf.open() as doc:
            doc.insert_pdf(pymupdf.open(stream=make_scanned_pdf(["a", "b"]), filetype="pdf"))
            for n in range(5):
                doc.insert_pdf(pymupdf.open(stream=make_pdf([prose(3, n)]), filetype="pdf"))
            data = doc.tobytes()
        monkeypatch.setattr(settings, "ocr_max_pages", 2)
        assert upload(client, auth, owner, data).status_code == 201

    def test_the_limit_does_not_apply_when_reading_is_switched_off(self, client, auth, owner, queued_reads, monkeypatch):
        monkeypatch.setattr(settings, "ocr_enabled", False)
        monkeypatch.setattr(settings, "ocr_max_pages", 1)
        assert upload(client, auth, owner, self.scans(3)).status_code == 201

    def test_the_paket_limit_still_comes_after_a_pass(self, client, auth, make_user, queued_reads, monkeypatch):
        free = make_user("free")
        monkeypatch.setattr(settings, "ocr_max_pages", 500)
        res = upload(client, auth, free, make_pdf([prose(1, n) for n in range(51)]))
        assert res.status_code == 402 and "Batas halaman" in res.json()["detail"]

    def test_an_epub_is_not_counted(self, client, auth, owner, monkeypatch):
        from tests.builders import make_epub

        monkeypatch.setattr(settings, "ocr_max_pages", 1)
        epub = make_epub([("a.xhtml", f"<h1>Bab Satu</h1><p>{prose(3)}</p>")])
        assert upload(client, auth, owner, epub, "Novel.epub", "application/epub+zip").status_code == 201
