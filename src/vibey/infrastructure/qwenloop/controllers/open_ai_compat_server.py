# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.model_profile import ModelProfile
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.infrastructure.qwenloop.controllers.interfaces.open_ai_compat_server_interface import (
    OpenAiCompatServerInterface,
)
from vibey.infrastructure.qwenloop.controllers.open_ai_server import OpenAIServer
from vibey.infrastructure.qwenloop.services.inference import Inference
from vibey.infrastructure.qwenloop.services.interfaces.server_process_group_interface import (
    ServerProcessGroupInterface,
)
from vibey.infrastructure.qwenloop.services.interfaces.server_process_spawner_interface import (
    ServerProcessSpawnerInterface,
)


class OpenAICompatServer(OpenAIServer, OpenAiCompatServerInterface):
    """An OpenAI-compatible server qwenloop attaches to and never starts or stops (ADR 0003).

    Ollama is the primary target, but anything serving `GET /models` and
    `POST /chat/completions` under its base URL qualifies: LM Studio, a vLLM somebody
    else runs, a hosted gateway. `owned` is always False, so `stop()` is a no-op, and
    `start()` spawns nothing: it proves the endpoint is up and serves the configured
    model, or fails saying which of the two it is not.
    """

    backend = Backend.OPENAI_COMPAT

    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        api_key: str = "",
        timeout_seconds: float = 5,
        context_window: int = 32_768,
        cache_dir: Path | None = None,
        opener: Callable[..., Any] | None = None,
        spawner: ServerProcessSpawnerInterface | None = None,
        processes: ServerProcessGroupInterface | None = None,
    ) -> None:
        super().__init__(cache_dir, opener=opener, spawner=spawner, processes=processes)
        base = base_url.rstrip("/")
        parts = urlsplit(base)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            raise ValueError(f"base_url must be an http:// or https:// URL, got {base!r}")
        if parts.username is not None or parts.password is not None:
            raise ValueError("base_url must not include credentials; use QWENLOOP_API_KEY")
        self.base_url = base
        self.model = model
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._context_window = context_window

    @property
    def profile(self) -> ModelProfile:
        """What a run records about the model: the endpoint serves it, so it pins nothing."""
        return ModelProfile(
            name=self.model,
            backend=Backend.OPENAI_COMPAT,
            repository=self.base_url,
            revision="endpoint-managed",
            filename=None,
            sha256=None,
            size=None,
            quantization="endpoint-managed",
            context_window=self._context_window,
        )

    def inspect(self, profile: ModelProfile) -> ServerInfo:
        return ServerInfo(
            backend=Backend.OPENAI_COMPAT,
            profile=profile.name,
            endpoint=self.base_url,
            owned=False,
            healthy=False,
            token=self._api_key,
            model=self.model,
        )

    async def install(self, profile: ModelProfile) -> Path:
        raise RuntimeError(
            f"an openai-compat endpoint installs its own models; pull {self.model!r} on "
            f"{self.base_url} (Ollama: `ollama pull {self.model}`)"
        )

    async def start(self, profile: ModelProfile) -> ServerInfo:
        await self.check()
        return replace(self.inspect(profile), healthy=True)

    async def health(self, info: ServerInfo) -> bool:
        try:
            await self.check()
        except RuntimeError:
            return False
        return True

    async def stop(self, info: ServerInfo) -> None:
        """Never stops a server qwenloop did not start."""
        del info

    async def check(self) -> str:
        """The served model id matching `model`, or RuntimeError saying what is wrong."""
        url = f"{self.base_url}/models"
        request = urllib.request.Request(url, headers=self._auth(self._api_key))
        try:
            body = await asyncio.to_thread(self._fetch, request)
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"openai-compat endpoint {url} refused the model list: {Inference._http_error_detail(exc)}"
            ) from exc
        except OSError as exc:
            reason = getattr(exc, "reason", None) or exc
            raise RuntimeError(
                f"openai-compat endpoint {url} is unreachable ({reason}); is the server "
                "running? (Ollama: `ollama serve`)"
            ) from exc
        served = self._served_models(body)
        if served is None:
            raise RuntimeError(
                f"openai-compat endpoint {url} did not answer with an OpenAI-compatible "
                'model list ({"data": [{"id": ...}]})'
            )
        match = self._matching(self.model, served)
        if match is None:
            listing = ", ".join(served) or "no models at all"
            raise RuntimeError(
                f"model {self.model!r} is not served by {self.base_url} (it serves: "
                f"{listing}); pull it first (Ollama: `ollama pull {self.model}`)"
            )
        return match

    def _fetch(self, request: urllib.request.Request) -> bytes:
        # The scheme was restricted to http/https in __init__, so this cannot open a file:
        # or ftp: URL, which is the whole of what B310 guards against.
        with self._open(request, timeout=self._timeout_seconds) as response:
            return bytes(response.read())

    @staticmethod
    def _served_models(body: bytes) -> tuple[str, ...] | None:
        try:
            parsed = json.loads(body)
        except ValueError:
            return None
        data = parsed.get("data") if isinstance(parsed, dict) else None
        if not isinstance(data, list):
            return None
        return tuple(str(item["id"]) for item in data if isinstance(item, dict) and "id" in item)

    @staticmethod
    def _matching(model: str, served: tuple[str, ...]) -> str | None:
        """Exact match, or Ollama's implicit `:latest` for an untagged name."""
        if model in served:
            return model
        if ":" not in model and f"{model}:latest" in served:
            return f"{model}:latest"
        return None
