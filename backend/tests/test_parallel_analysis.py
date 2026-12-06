import queue
import threading

import pytest

from app.core.config import Settings, settings
from app.services import jobs


@pytest.fixture
def isolated(monkeypatch):
    source: "queue.Queue[int]" = queue.Queue()
    monkeypatch.setattr(jobs, "_queue", source)
    monkeypatch.setattr(jobs, "_workers", [])
    return source


def overlapping(monkeypatch, wait: float):
    entered: list[int] = []
    release = threading.Event()
    second = threading.Event()

    def fake_process(doc_id):
        entered.append(doc_id)
        if len(entered) == 2:
            second.set()
        release.wait(5)

    monkeypatch.setattr(jobs, "process", fake_process)
    jobs.start_worker()
    jobs.enqueue(1)
    jobs.enqueue(2)
    together = second.wait(wait)
    return entered, release, together


class TestDefaults:
    def test_a_session_lasts_seven_days(self):
        assert Settings.model_fields["access_token_minutes"].default == 60 * 24 * 7

    def test_two_books_are_analysed_at_once_by_default(self):
        assert Settings.model_fields["analysis_workers"].default == 2


class TestWorkers:
    def test_the_second_book_does_not_wait_for_the_first(self, isolated, monkeypatch):
        monkeypatch.setattr(settings, "analysis_workers", 2)
        entered, release, together = overlapping(monkeypatch, wait=3)
        release.set()
        isolated.join()
        assert together
        assert sorted(entered) == [1, 2]

    def test_with_one_worker_the_second_book_waits(self, isolated, monkeypatch):
        monkeypatch.setattr(settings, "analysis_workers", 1)
        entered, release, together = overlapping(monkeypatch, wait=0.5)
        assert not together
        assert entered == [1]
        release.set()
        isolated.join()
        assert entered == [1, 2]

    @pytest.mark.parametrize("value", [0, -3])
    def test_there_is_always_at_least_one_worker(self, isolated, monkeypatch, value):
        monkeypatch.setattr(settings, "analysis_workers", value)
        jobs.start_worker()
        assert len(jobs._workers) == 1

    def test_starting_twice_adds_no_workers(self, isolated, monkeypatch):
        monkeypatch.setattr(settings, "analysis_workers", 2)
        jobs.start_worker()
        jobs.start_worker()
        assert len(jobs._workers) == 2

    def test_a_crashing_book_does_not_stop_its_worker(self, isolated, monkeypatch):
        monkeypatch.setattr(settings, "analysis_workers", 1)
        seen: list[int] = []

        def fake_process(doc_id):
            seen.append(doc_id)
            if doc_id == 1:
                raise RuntimeError("rusak")

        monkeypatch.setattr(jobs, "process", fake_process)
        jobs.start_worker()
        jobs.enqueue(1)
        jobs.enqueue(2)
        isolated.join()
        assert seen == [1, 2]

    def test_unfinished_books_are_each_picked_up_once_after_a_restart(self, isolated, monkeypatch, db, make_user, make_doc):
        monkeypatch.setattr(settings, "analysis_workers", 2)
        user = make_user("free")
        books = [make_doc(user), make_doc(user), make_doc(user)]
        for book, state in zip(books, ("queued", "analyzing", "done")):
            book.status = state
        db.commit()
        seen: list[int] = []
        monkeypatch.setattr(jobs, "process", seen.append)
        jobs.start_worker()
        isolated.join()
        assert sorted(seen) == sorted([books[0].id, books[1].id])
