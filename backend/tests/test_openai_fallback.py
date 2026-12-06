import io
import json
import urllib.error
import urllib.request

import pytest

from app.core.config import Settings, settings
from app.services import summarizer
from tests.gemini_fake import clock, gemini  # noqa: F401
from tests.router_fake import BASE, KEY, Router, router  # noqa: F401

OPENAI = "https://openai.test/v1"
OPENAI_KEY = "kunci-openai-rahasia"
SCHEMA = {"type": "OBJECT", "properties": {"ok": {"type": "BOOLEAN"}}}


@pytest.fixture
def openai(router, monkeypatch):
    """Endpoint OpenAI tiruan; 9router tiruan tetap menjawab di BASE."""
    fake = Router()
    fake.default = ("text", "Dari OpenAI")
    routed = urllib.request.urlopen

    def dispatch(req, timeout=None):
        if req.full_url.startswith(OPENAI):
            return fake(req, timeout)
        return routed(req, timeout)

    monkeypatch.setattr(urllib.request, "urlopen", dispatch)
    monkeypatch.setattr(settings, "openai_base_url", OPENAI)
    monkeypatch.setattr(settings, "openai_api_key", OPENAI_KEY)
    monkeypatch.setattr(settings, "openai_model", "om1")
    monkeypatch.setattr(settings, "openai_timeout", 45.0)
    monkeypatch.setattr(summarizer.time, "sleep", lambda s: None)
    return fake


def no_router(monkeypatch):
    for field in ("router_base_url", "router_api_key", "router_model"):
        monkeypatch.setattr(settings, field, "")


class TestDefaults:
    def test_openai_points_at_the_official_api_and_is_off_without_a_key(self):
        fields = Settings.model_fields
        assert fields["openai_base_url"].default == "https://api.openai.com/v1"
        assert fields["openai_api_key"].default == ""
        assert fields["openai_model"].default == ""

    def test_a_key_without_a_model_does_not_count_as_configured(self, monkeypatch):
        monkeypatch.setattr(settings, "openai_api_key", "x")
        monkeypatch.setattr(settings, "openai_model", "")
        assert not summarizer.openai_active()

    def test_openai_alone_makes_the_ai_available(self, openai, monkeypatch):
        no_router(monkeypatch)
        monkeypatch.setattr(settings, "gemini_api_key", "")
        assert summarizer.configured()


class TestOrder:
    def test_the_router_answers_first_and_openai_is_not_called(self, router, openai):
        assert summarizer._generate("Halo") == "Dari router"
        assert openai.calls == []

    @pytest.mark.parametrize("failure", [("http", 500, "x"), ("http", 429, "{}"), ("http", 404, "model"), ("filtered",)])
    def test_openai_answers_when_the_router_fails(self, router, openai, gemini, failure):
        router.add(failure, failure)
        assert summarizer._generate("Halo") == "Dari OpenAI"
        assert gemini.calls == []

    def test_openai_is_used_while_the_router_is_cooling_down(self, router, openai, gemini):
        router.add(("http", 500, "x"))
        summarizer._generate("Pertama")
        calls = len(router.calls)
        assert summarizer._generate("Kedua") == "Dari OpenAI"
        assert len(router.calls) == calls
        assert gemini.calls == []

    def test_gemini_is_the_last_resort_when_both_fail(self, router, openai, gemini, monkeypatch):
        monkeypatch.setattr(settings, "gemini_api_key", "kunci-gemini")
        router.add(("http", 500, "x"))
        openai.add(("http", 500, "x"))
        summarizer._generate("Halo")
        assert len(gemini.calls) == 1

    def test_without_gemini_the_openai_error_is_raised(self, router, openai, monkeypatch):
        monkeypatch.setattr(settings, "gemini_api_key", "")
        router.add(("http", 500, "x"))
        openai.add(("http", 401, "kunci salah"))
        with pytest.raises(summarizer.SummaryError, match="OpenAI menolak permintaan \\(401\\)"):
            summarizer._generate("Halo")

    def test_openai_works_without_a_router(self, openai, gemini, monkeypatch):
        no_router(monkeypatch)
        assert summarizer._generate("Halo") == "Dari OpenAI"
        assert gemini.calls == []

    def test_a_safety_block_from_openai_stays_a_safety_block(self, openai, monkeypatch):
        no_router(monkeypatch)
        monkeypatch.setattr(settings, "gemini_api_key", "")
        openai.add(("filtered",))
        with pytest.raises(summarizer.SafetyBlock):
            summarizer._generate("Halo")

    def test_a_temporary_openai_failure_is_retried_once(self, openai, monkeypatch):
        no_router(monkeypatch)
        openai.add(("net",))
        assert summarizer._generate("Halo") == "Dari OpenAI"
        assert len(openai.calls) == 2


class TestRequest:
    def test_it_posts_to_the_openai_url_with_its_own_key_and_model(self, openai, monkeypatch):
        no_router(monkeypatch)
        summarizer._generate("Halo")
        call = openai.calls[0]
        assert call["url"] == f"{OPENAI}/chat/completions"
        assert call["auth"] == f"Bearer {OPENAI_KEY}"
        assert call["body"]["model"] == "om1"
        assert call["timeout"] == 45.0

    def test_the_router_key_is_never_sent_to_openai(self, router, openai):
        router.add(("http", 500, "x"))
        summarizer._generate("Halo")
        call = openai.calls[0]
        assert KEY not in call["auth"] and KEY not in str(call["body"])

    def test_it_uses_max_completion_tokens_and_no_temperature(self, openai, monkeypatch):
        no_router(monkeypatch)
        summarizer._generate("Halo", temperature=0.1, max_tokens=777)
        body = openai.calls[0]["body"]
        assert "max_tokens" not in body and "temperature" not in body
        assert body["max_completion_tokens"] == settings.openai_min_output_tokens

    def test_a_larger_request_keeps_its_own_limit(self, openai, monkeypatch):
        no_router(monkeypatch)
        monkeypatch.setattr(settings, "openai_min_output_tokens", 100)
        summarizer._generate("Halo", max_tokens=777)
        assert openai.calls[0]["body"]["max_completion_tokens"] == 777

    def test_the_router_request_is_unchanged(self, router, openai):
        summarizer._generate("Halo", temperature=0.1, max_tokens=777)
        body = router.calls[0]["body"]
        assert body["temperature"] == 0.1 and body["max_tokens"] == 777
        assert "max_completion_tokens" not in body

    def test_json_is_requested_and_checked(self, openai, monkeypatch):
        no_router(monkeypatch)
        openai.add(("text", '{"ok": true}'))
        assert json.loads(summarizer._generate("Halo", schema=SCHEMA)) == {"ok": True}
        assert openai.calls[0]["body"]["response_format"] == {"type": "json_object"}

    def test_images_are_sent_as_data_urls(self, openai, monkeypatch):
        no_router(monkeypatch)
        summarizer._generate("Baca", images=[b"gambar"])
        assert openai.calls[0]["images"][0].startswith("data:image/jpeg;base64,")

    def test_the_key_is_hidden_in_error_messages(self, openai, monkeypatch):
        no_router(monkeypatch)
        monkeypatch.setattr(settings, "gemini_api_key", "")
        openai.add(("http", 400, f"kunci {OPENAI_KEY} salah"))
        with pytest.raises(summarizer.SummaryError) as caught:
            summarizer._generate("Halo")
        assert OPENAI_KEY not in str(caught.value)
