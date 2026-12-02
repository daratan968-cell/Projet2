import json

import httpx
import pytest

from app.llm.client import FakeLLMClient, LLMError, OllamaClient, get_llm_client


class FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            request = httpx.Request("POST", "http://ollama:11434/api/chat")
            response = httpx.Response(self.status_code, request=request)
            raise httpx.HTTPStatusError(
                f"HTTP error {self.status_code}",
                request=request,
                response=response,
            )

    def json(self) -> dict:
        return self._payload


def test_sends_schema_and_returns_content(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: dict = {}

    def fake_post(url: str, json: dict, timeout: float) -> FakeResponse:
        sent.update(url=url, body=json, timeout=timeout)
        return FakeResponse({"message": {"content": '{"questions": []}'}})

    monkeypatch.setattr(httpx, "post", fake_post)

    schema = {"type": "object", "properties": {"questions": {"type": "array"}}}
    client = OllamaClient("http://ollama:11434/", "qwen2.5:3b", timeout=5)
    output = client.generate_json("sys", "prompt", schema)

    assert output == '{"questions": []}'
    assert sent["url"] == "http://ollama:11434/api/chat"
    assert sent["body"]["model"] == "qwen2.5:3b"
    assert sent["body"]["format"] == schema
    assert sent["body"]["stream"] is False
    assert sent["body"]["options"]["temperature"] == 0.2
    assert sent["timeout"] == 5


def test_timeout_becomes_llm_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def slow_post(*args, **kwargs):
        raise httpx.ReadTimeout("too slow")

    monkeypatch.setattr(httpx, "post", slow_post)

    client = OllamaClient("http://ollama:11434", "qwen2.5:3b", timeout=1)
    with pytest.raises(LLMError, match="уақыты"):
        client.generate_json("sys", "prompt", {})


def test_http_500_becomes_llm_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def server_error_post(*args, **kwargs) -> FakeResponse:
        return FakeResponse({}, status_code=500)

    monkeypatch.setattr(httpx, "post", server_error_post)

    client = OllamaClient("http://ollama:11434", "qwen2.5:3b", timeout=5)
    with pytest.raises(LLMError, match="LLM қатесі"):
        client.generate_json("sys", "prompt", {})


def test_ollama_status_variants(monkeypatch: pytest.MonkeyPatch) -> None:
    def ok_with_model(url: str, timeout: float) -> FakeResponse:
        return FakeResponse({"models": [{"name": "qwen2.5:3b"}]})

    monkeypatch.setattr(httpx, "get", ok_with_model)
    assert OllamaClient("http://ollama:11434", "qwen2.5:3b").status() == "up"
    assert OllamaClient("http://ollama:11434", "qwen2.5:7b").status() == "model-missing"

    def down_get(url: str, timeout: float):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "get", down_get)
    assert OllamaClient("http://ollama:11434", "qwen2.5:3b").status() == "down"


def test_fake_llm_client_and_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeLLMClient()
    assert fake.status() == "fake"
    data = json.loads(fake.generate_json("sys", "prompt", {}))
    assert "questions" in data
    assert len(data["questions"]) >= 1

    monkeypatch.setattr("app.llm.client.settings.llm_provider", "fake")
    assert isinstance(get_llm_client(), FakeLLMClient)
