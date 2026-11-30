import json
from datetime import datetime, timedelta

import pytest

from app.db import models
from app.services import characters, heaviness, jobs, llm_analyzer, summarizer


def no_scenes(prompt, **kwargs):
    return json.dumps({"adegan": []})


@pytest.fixture
def calls(monkeypatch):
    seen = []
    monkeypatch.setattr(llm_analyzer, "_generate", no_scenes)
    monkeypatch.setattr(jobs, "configured", lambda: True)
    monkeypatch.setattr(heaviness, "rate_document", lambda d: (30.0, "catatan"))
    monkeypatch.setattr(jobs.character_ai, "available", lambda: True)
    monkeypatch.setattr(characters, "run", lambda doc_id: seen.append(("characters", doc_id)))
    monkeypatch.setattr(summarizer, "start", lambda doc_id: seen.append(("summary", doc_id)))
    return seen


def reload(db, doc_id):
    db.expire_all()
    return db.get(models.Document, doc_id)


class TestAutomaticSummary:
    @pytest.mark.parametrize("tier", ["middle", "high"])
    def test_middle_and_above_get_a_summary_after_the_analysis(self, db, make_user, make_doc, calls, tier):
        doc = make_doc(make_user(tier, expires_at=datetime.utcnow() + timedelta(days=10)))
        jobs.process(doc.id)
        assert ("summary", doc.id) in calls
        assert reload(db, doc.id).summary_status == "running"

    def test_the_summary_starts_before_the_slower_character_detection_so_it_does_not_wait_for_it(self, db, make_user, make_doc, calls):
        doc = make_doc(make_user("middle", expires_at=datetime.utcnow() + timedelta(days=10)))
        jobs.process(doc.id)
        assert calls == [("summary", doc.id), ("characters", doc.id)]

    def test_the_summary_is_already_marked_as_running_while_characters_are_detected(self, db, make_user, make_doc, calls, monkeypatch):
        seen = []

        def watch(doc_id):
            db.expire_all()
            seen.append(db.get(models.Document, doc_id).summary_status)

        monkeypatch.setattr(characters, "run", watch)
        doc = make_doc(make_user("middle", expires_at=datetime.utcnow() + timedelta(days=10)))
        jobs.process(doc.id)
        assert seen == ["running"]

    def test_a_failing_character_detection_does_not_stop_the_summary_that_already_started(self, db, make_user, make_doc, calls, monkeypatch):
        def broken(doc_id):
            raise RuntimeError("tokoh gagal")

        monkeypatch.setattr(characters, "run", broken)
        doc = make_doc(make_user("middle", expires_at=datetime.utcnow() + timedelta(days=10)))
        jobs.process(doc.id)
        assert ("summary", doc.id) in calls

    def test_standard_accounts_get_neither(self, db, make_user, make_doc, calls):
        doc = make_doc(make_user("free"))
        jobs.process(doc.id)
        assert calls == []
        assert reload(db, doc.id).summary_status is None

    def test_an_expired_paid_plan_counts_as_standard(self, db, make_user, make_doc, calls):
        doc = make_doc(make_user("middle", expires_at=datetime.utcnow() - timedelta(days=1)))
        jobs.process(doc.id)
        assert calls == []

    def test_without_the_ai_service_no_summary_is_started(self, db, make_user, make_doc, calls, monkeypatch):
        monkeypatch.setattr(jobs, "configured", lambda: False)
        doc = make_doc(make_user("middle", expires_at=datetime.utcnow() + timedelta(days=10)))
        jobs.process(doc.id)
        assert ("summary", doc.id) not in calls
        assert reload(db, doc.id).summary_status is None

    def test_a_summary_already_running_is_not_started_twice(self, db, make_user, make_doc, calls):
        doc = make_doc(make_user("middle", expires_at=datetime.utcnow() + timedelta(days=10)))
        doc.summary_status = "running"
        db.commit()
        jobs.process(doc.id)
        assert ("summary", doc.id) not in calls

    def test_an_old_summary_is_replaced_by_the_new_run(self, db, make_user, make_doc, calls):
        doc = make_doc(make_user("middle", expires_at=datetime.utcnow() + timedelta(days=10)), summary="Lama.")
        jobs.process(doc.id)
        done = reload(db, doc.id)
        assert done.summary is None and done.summary_status == "running"

    def test_a_failure_to_start_does_not_fail_the_analysis(self, db, make_user, make_doc, calls, monkeypatch):
        def boom(doc_id):
            raise RuntimeError("tidak bisa")

        monkeypatch.setattr(summarizer, "start", boom)
        doc = make_doc(make_user("middle", expires_at=datetime.utcnow() + timedelta(days=10)))
        jobs.process(doc.id)
        assert reload(db, doc.id).status == "done"

    def test_a_failed_analysis_starts_nothing(self, db, make_user, make_doc, calls, monkeypatch):
        def explode(prompt, **kwargs):
            raise RuntimeError("mati")

        monkeypatch.setattr(llm_analyzer, "_generate", explode)
        doc = make_doc(make_user("middle", expires_at=datetime.utcnow() + timedelta(days=10)))
        jobs.process(doc.id)
        assert reload(db, doc.id).status == "failed"
        assert calls == []

    def test_the_summary_start_does_not_use_any_quota(self, db, make_user, make_doc, calls):
        doc = make_doc(make_user("middle", expires_at=datetime.utcnow() + timedelta(days=10)))
        jobs.process(doc.id)
        assert db.query(models.UsageQuota).count() == 0
