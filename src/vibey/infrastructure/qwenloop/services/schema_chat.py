# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from vibey.infrastructure.qwenloop.services.interfaces.schema_chat_interface import (
    SchemaChatInterface,
)


class SchemaChat(SchemaChatInterface):
    """Ollama's native `/api/chat` with a schema, never cutting an oversized prompt.

    The reply is returned whole for the caller to judge: the guards against a partial prompt
    or answer are the caller's (vibey-gh's `SizedChat`), so they are written once."""

    #: The reasoning text is only ever quoted in a refusal, and the run's captured output is
    #: capped, so only its start travels back.
    THINKING_CHARS = 2000

    def __init__(self, *, opener: Callable[..., Any] | None = None) -> None:
        self._opener = opener or urllib.request.urlopen

    def ask(
        self,
        *,
        endpoint: str,
        model: str,
        system: str,
        user: str,
        schema: Mapping[str, Any],
        num_ctx: int,
        num_predict: int | None,
        think: str,
        timeout: int,
    ) -> dict[str, Any]:
        options: dict[str, Any] = {"temperature": 0, "num_ctx": num_ctx}
        if num_predict is not None:
            options["num_predict"] = num_predict
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "format": dict(schema),
            "stream": False,
            "truncate": False,
            "shift": False,
            "options": options,
        }
        if think:
            payload["think"] = think
        # The configured base URL is OpenAI-compatible (`/v1`); the native API is beside it.
        root = endpoint.rstrip("/").removesuffix("/v1")
        request = urllib.request.Request(
            f"{root}/api/chat",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with self._opener(request, timeout=timeout) as response:
            body = json.loads(response.read())
        if not isinstance(body, dict):
            raise ValueError(f"expected a JSON object, got {type(body).__name__}")
        message = body.get("message")
        if isinstance(message, dict) and isinstance(message.get("thinking"), str):
            body["message"] = {**message, "thinking": message["thinking"][: self.THINKING_CHARS]}
        return body
