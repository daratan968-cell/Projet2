import json
from typing import Any, Protocol

import httpx

from app.core.config import settings


class LLMError(Exception):
    """Ошибка взаимодействия с локальной или внешней LLM."""


class LLMClient(Protocol):
    """Интерфейс клиента генерации структурированного JSON от LLM."""

    def generate_json(self, system: str, prompt: str, schema: dict[str, Any]) -> str:
        """Отправить промпт и вернуть ответ LLM в виде JSON-строки."""
        ...

    def status(self) -> str:
        """Вернуть текущий статус доступности провайдера LLM."""
        ...


class OllamaClient:
    """HTTP-клиент для работы с локальным сервером Ollama."""

    def __init__(self, base_url: str, model: str, timeout: float = 60) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def generate_json(self, system: str, prompt: str, schema: dict[str, Any]) -> str:
        """Запросить у Ollama генерацию ответа строго по JSON Schema."""
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "format": schema,
            "stream": False,
            "options": {"temperature": 0.2},
        }
        try:
            response = httpx.post(
                f"{self.base_url}/api/chat",
                json=body,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()["message"]["content"]
        except httpx.TimeoutException as exc:
            raise LLMError(f"LLM жауап беру уақыты өтті ({self.timeout} с)") from exc
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            raise LLMError(f"LLM қатесі: {exc!r}") from exc

    def status(self) -> str:
        """Проверить доступность Ollama и наличие выбранной модели."""
        try:
            response = httpx.get(f"{self.base_url}/api/tags", timeout=2.0)
            response.raise_for_status()
            models = response.json().get("models", [])
        except (httpx.HTTPError, TypeError, ValueError):
            return "down"

        installed_names = {
            name
            for item in models
            if isinstance(item, dict)
            for name in (item.get("name"), item.get("model"))
            if isinstance(name, str)
        }
        if self.model in installed_names or f"{self.model}:latest" in installed_names:
            return "up"
        return "model-missing"


class FakeLLMClient:
    """Детерминированный клиент-заглушка для тестов и работы без Ollama."""

    def generate_json(self, system: str, prompt: str, schema: dict[str, Any]) -> str:
        """Вернуть фиксированный валидный JSON без сетевых запросов."""
        payload = {
            "questions": [
                {
                    "text": "Что такое HTTP-запрос в веб-приложении?",
                    "options": [
                        "Сообщение клиента серверу по протоколу HTTP",
                        "Язык разметки веб-страниц",
                        "Система управления базами данных",
                        "Формат сжатия изображений",
                    ],
                    "correct_index": 0,
                }
            ]
        }
        return json.dumps(payload, ensure_ascii=False)

    def status(self) -> str:
        """Вернуть статус заглушки."""
        return "fake"


def get_llm_client() -> LLMClient:
    """Фабрика клиента LLM согласно настройкам приложения."""
    if settings.llm_provider == "fake":
        return FakeLLMClient()
    return OllamaClient(
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        timeout=settings.llm_timeout_seconds,
    )
