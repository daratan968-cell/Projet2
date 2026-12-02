import pytest
from fastapi.testclient import TestClient

from app.llm.client import FakeLLMClient
from app.main import app


def test_health_returns_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.routers.health.get_llm_client", FakeLLMClient)
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["services"]["llm"] == "fake"
    assert body["services"]["database"] in {"up", "down"}


def test_health_when_ollama_is_down(monkeypatch: pytest.MonkeyPatch) -> None:
    class DownLLMClient:
        def status(self) -> str:
            return "down"

    monkeypatch.setattr("app.routers.health.get_llm_client", DownLLMClient)
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["services"]["llm"] == "down"
