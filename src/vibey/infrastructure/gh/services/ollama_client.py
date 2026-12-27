# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
    OllamaClientInterface,
)


class OllamaClient(OllamaClientInterface):
    """An Ollama runner over its HTTP API, with the transport injectable for tests."""

    def __init__(
        self,
        base_url: str,
        *,
        timeout_s: float = 10.0,
        opener: Callable[..., Any] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._timeout_s = timeout_s
        self._open = opener or urllib.request.urlopen

    def _request(
        self, path: str, body: Mapping[str, Any] | None = None, timeout_s: float | None = None
    ) -> tuple[int, Any]:
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="GET" if data is None else "POST",
        )
        try:
            with self._open(request, timeout=timeout_s or self._timeout_s) as response:
                status, raw = int(getattr(response, "status", 200)), response.read()
        except urllib.error.HTTPError as exc:
            status, raw = exc.code, exc.read()
        except (OSError, ValueError):
            return 0, None
        try:
            return status, json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return status, None

    def version(self) -> str:
        _, data = self._request("/api/version")
        return str(data.get("version", "")) if isinstance(data, dict) else ""

    def loaded(self) -> list[dict[str, Any]] | None:
        _, data = self._request("/api/ps")
        if not isinstance(data, dict) or not isinstance(data.get("models"), list):
            return None
        return [entry for entry in data["models"] if isinstance(entry, dict)]

    def digest(self, model: str) -> str:
        _, data = self._request("/api/tags")
        if not isinstance(data, dict):
            return ""
        names = {model} if ":" in model.rsplit("/", 1)[-1] else {model, f"{model}:latest"}
        for entry in data.get("models", []) or []:
            if isinstance(entry, dict) and (
                entry.get("name") in names or entry.get("model") in names
            ):
                return str(entry.get("digest", ""))
        return ""

    def chat(self, body: Mapping[str, Any], timeout_s: float) -> tuple[int, dict[str, Any]]:
        status, data = self._request("/api/chat", body, timeout_s)
        if isinstance(data, dict):
            return status, data
        return status, {"error": "no answer" if status == 0 else "an answer that was not JSON"}
