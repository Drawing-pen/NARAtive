import pytest

from app.api.routers import documents
from app.core.config import settings
from app.db import models
from app.services import language
from tests.builders import make_epub

INDONESIAN = (
    "Rana berjalan menyusuri lorong yang panjang itu sambil mengingat percakapan semalam dengan ibunya. "
    "Dia tidak yakin apa yang harus dikatakan kepada mereka karena semuanya sudah terlalu rumit untuk dijelaskan. "
    "Kalau saja aku bisa kembali, kata dia pelan, aku akan memilih jalan yang lain dari ini. "
) * 4
ENGLISH = (
    "Rana walked down the long corridor, thinking about the conversation she had with her mother the night before. "
    "She was not sure what to say to them because everything had become too complicated to explain. "
    "If only I could go back, she said quietly, I would choose another road than this one. "
) * 4
SPANISH = (
    "Rana caminaba por el largo pasillo pensando en la conversación que había tenido con su madre la noche anterior. "
    "No estaba segura de qué decirles porque todo se había vuelto demasiado complicado para explicarlo. "
) * 4
GERMAN = (
    "Rana ging den langen Flur entlang und dachte an das Gespräch mit ihrer Mutter in der vergangenen Nacht. "
    "Sie wusste nicht, was sie ihnen sagen sollte, weil alles zu kompliziert geworden war, um es zu erklären. "
) * 4
JAPANESE = "ラナは長い廊下を歩きながら、昨夜の母との会話を思い出していた。彼女は何を言えばいいのかわからなかった。" * 8
ARABIC = "كانت رنا تمشي في الممر الطويل وهي تتذكر المحادثة التي دارت مع والدتها في الليلة الماضية ولم تكن تعرف ماذا تقول." * 5


class TestDetect:
    def test_indonesian(self):
        assert language.detect([INDONESIAN]) == "id"

    def test_english(self):
        assert language.detect([ENGLISH]) == "en"

    @pytest.mark.parametrize("sample", [SPANISH, GERMAN, JAPANESE, ARABIC])
    def test_other_languages(self, sample):
        assert language.detect([sample]) == "other"

    def test_text_too_short_gives_nothing(self):
        assert language.detect(["Halo dunia."]) is None

    def test_empty_gives_nothing(self):
        assert language.detect([]) is None
        assert language.detect([""]) is None

    def test_a_short_unsegmented_text_gives_nothing(self):
        assert language.detect(["あ" * 50]) is None

    def test_a_long_unsegmented_text_is_another_language(self):
        assert language.detect(["あ" * 400]) == "other"

    def test_many_short_paragraphs_are_joined(self):
        paragraphs = [s.strip() + "." for s in INDONESIAN.split(".") if s.strip()]
        assert language.detect(paragraphs) == "id"

    def test_numbers_and_punctuation_do_not_count_as_words(self):
        assert language.detect(["1234 5678 ... !!! ??? " * 50]) is None

    def test_a_mostly_english_book_with_some_indonesian_is_english(self):
        assert language.detect([ENGLISH + INDONESIAN[:200]]) == "en"

    def test_a_mostly_indonesian_book_with_some_english_is_indonesian(self):
        assert language.detect([INDONESIAN + ENGLISH[:200]]) == "id"

    def test_only_the_beginning_of_a_long_text_is_inspected(self):
        assert language.detect([INDONESIAN * 40 + SPANISH * 400]) == "id"

    def test_threshold_boundary(self, monkeypatch):
        monkeypatch.setattr(language, "OTHER_BELOW", 1.1)
        assert language.detect([INDONESIAN]) == "other"

    def test_word_lists_do_not_overlap_in_ways_that_hide_a_language(self):
        assert not language.INDONESIAN & language.ENGLISH


@pytest.fixture(autouse=True)
def environment(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    monkeypatch.setattr(documents, "analysis_ready", lambda: True)
    monkeypatch.setattr(documents, "enqueue", lambda doc_id: None)


def book(text):
    paragraphs = "".join(f"<p>{sentence.strip()}.</p>" for sentence in text.split(".") if sentence.strip())
    return make_epub([("a.xhtml", f"<h1>Bab 1</h1>{paragraphs}"), ("b.xhtml", f"<h1>Bab 2</h1>{paragraphs}")])


class TestStoredLanguage:
    def upload(self, client, auth, user, text):
        return client.post("/documents", files={"file": ("Novel.epub", book(text), "application/epub+zip")}, headers=auth(user))

    @pytest.mark.parametrize(("text", "expected"), [(INDONESIAN, "id"), (ENGLISH, "en"), (SPANISH, "other")])
    def test_an_epub_records_its_language(self, client, db, auth, make_user, text, expected):
        user = make_user("free")
        res = self.upload(client, auth, user, text)
        assert res.status_code == 201
        assert res.json()["language"] == expected
        assert db.get(models.Document, res.json()["id"]).language == expected

    def test_a_book_in_another_language_is_still_processed(self, client, auth, make_user):
        res = self.upload(client, auth, make_user("free"), GERMAN)
        assert res.json()["status"] == "queued"

    def test_the_language_shows_in_the_detail_and_the_list(self, client, auth, make_user):
        user = make_user("free")
        doc_id = self.upload(client, auth, user, SPANISH).json()["id"]
        assert client.get(f"/documents/{doc_id}", headers=auth(user)).json()["language"] == "other"
        assert [d["language"] for d in client.get("/documents", headers=auth(user)).json()] == ["other"]

    def test_a_document_without_a_language_reports_none(self, client, db, auth, make_user):
        user = make_user("free")
        doc = models.Document(user_id=user.id, title="Lama", filename="lama.epub", page_count=1, paragraph_count=0, status="done")
        db.add(doc)
        db.commit()
        assert client.get(f"/documents/{doc.id}", headers=auth(user)).json()["language"] is None


class TestPdfLanguage:
    def test_the_reading_job_records_the_language(self, client, db, auth, make_user, tmp_path, monkeypatch):
        from app.services import reader_jobs
        from tests.builders import make_pdf

        user = make_user("free")
        monkeypatch.setattr(reader_jobs, "enqueue_read", lambda doc_id: None)
        monkeypatch.setattr(reader_jobs.jobs, "enqueue", lambda doc_id: None)
        pages = [f"Bab {n}\n\n{SPANISH[:700]}" for n in range(1, 4)]
        res = client.post("/documents", files={"file": ("Buku.pdf", make_pdf(pages), "application/pdf")}, headers=auth(user))
        assert res.status_code == 201
        reader_jobs.process_read(res.json()["id"])
        db.expire_all()
        assert db.get(models.Document, res.json()["id"]).language == "other"
