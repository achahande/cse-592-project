"""LLM client tests. No network: the HTTP layer is replaced with fakes."""

import io
import urllib.error

import pytest

from niabench.llm import LLMError
from niabench.llm.base import as_messages
from niabench.llm.env import parse_dotenv, require_env
from niabench.llm.openai_compat import OpenAICompatibleClient

OK_BODY = {
    "model": "deepseek-flash",
    "choices": [{"message": {"content": "x1 = 5", "reasoning_content": "377 = 13*29"},
                 "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 10, "completion_tokens": 3},
}


def _client(**kw):
    return OpenAICompatibleClient("https://example.invalid", "key", "m", backoff_s=0, **kw)


def _http_error(code):
    return urllib.error.HTTPError("u", code, "err", {}, io.BytesIO(b"details"))


def test_parse_dotenv():
    text = "# comment\nDEEPSEEK_API_KEY=abc\nexport OTHER = 'q v'\nEMPTY=\nnot a line\n"
    assert parse_dotenv(text) == {"DEEPSEEK_API_KEY": "abc", "OTHER": "q v", "EMPTY": ""}


def test_missing_key_raises(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no .env here or in parents of tmp_path
    monkeypatch.delenv("NIABENCH_TEST_KEY", raising=False)
    with pytest.raises(LLMError, match="NIABENCH_TEST_KEY"):
        require_env("NIABENCH_TEST_KEY")


def test_as_messages():
    assert as_messages("hi", system="s") == [{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}]


def test_complete_builds_payload_and_parses(monkeypatch):
    sent = {}
    client = _client()

    def fake_post(payload):
        sent.update(payload)
        return OK_BODY

    monkeypatch.setattr(client, "_post", fake_post)
    r = client.complete(as_messages("q"), temperature=0.0, max_tokens=50, extra={"thinking": {"type": "enabled"}})
    assert sent["model"] == "m" and sent["temperature"] == 0.0 and sent["max_tokens"] == 50
    assert sent["thinking"] == {"type": "enabled"}
    assert (r.text, r.reasoning, r.finish_reason) == ("x1 = 5", "377 = 13*29", "stop")
    assert r.usage["completion_tokens"] == 3


def test_retries_then_succeeds(monkeypatch):
    client = _client(max_retries=2)
    calls = iter([_http_error(429), _http_error(503), OK_BODY])

    def fake_post(payload):
        item = next(calls)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(client, "_post", fake_post)
    assert client.complete(as_messages("q")).text == "x1 = 5"


def test_non_retryable_error(monkeypatch):
    client = _client()

    def fake_post(payload):
        raise _http_error(401)

    monkeypatch.setattr(client, "_post", fake_post)
    with pytest.raises(LLMError, match="HTTP 401"):
        client.complete(as_messages("q"))


def test_malformed_response(monkeypatch):
    client = _client()
    monkeypatch.setattr(client, "_post", lambda payload: {"error": "?"})
    with pytest.raises(LLMError, match="malformed"):
        client.complete(as_messages("q"))


def test_list_models(monkeypatch):
    import json as _json

    class FakeResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    body = _json.dumps({"data": [{"id": "b-model"}, {"id": "a-model"}]}).encode()
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: FakeResponse(body))
    assert _client().list_models() == ["a-model", "b-model"]
