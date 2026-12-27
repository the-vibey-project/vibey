# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ADR-0046 §4's runtime seam, over Ollama. It never raises for an unreachable runtime."""

from __future__ import annotations

import structlog

from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.infrastructure.engine.services.interfaces.model_runtime_interface import (
    ModelRuntimeInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_json_transport_interface import (
    OllamaJsonTransportInterface,
)
from vibey.infrastructure.engine.services.ollama_chat_client import OllamaChatClient
from vibey.infrastructure.engine.services.urllib_ollama_transport import UrllibOllamaTransport


class ModelRuntime(ModelRuntimeInterface):
    """Ollama's `/api/ps` and `keep_alive: 0`."""

    def __init__(
        self,
        *,
        base_url: str,
        transport: OllamaJsonTransportInterface | None = None,
        timeout: int = 10,
        logger: LoggerInterface | None = None,
    ) -> None:
        # The endpoint is validated and normalised by the chat client's one rule.
        self._base_url = OllamaChatClient(base_url=base_url).base_url
        self._transport: OllamaJsonTransportInterface = (
            transport if transport is not None else UrllibOllamaTransport()
        )
        self._timeout = timeout
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )

    @property
    def base_url(self) -> str:
        return self._base_url

    async def loaded(self) -> tuple[str, ...] | None:
        try:
            body = await self._transport.get_json(f"{self._base_url}/api/ps", timeout=self._timeout)
        except (OSError, ValueError) as exc:
            self._log.warning("model_runtime_unreachable", url=self._base_url, error=str(exc))
            return None
        models = body.get("models")
        if not isinstance(models, list):
            self._log.warning("model_runtime_unreadable", url=self._base_url)
            return None
        return tuple(
            item["name"]
            for item in models
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        )

    async def unload(self, model: str) -> bool:
        try:
            await self._transport.post_json(
                f"{self._base_url}/api/generate",
                {"model": model, "keep_alive": 0},
                timeout=self._timeout,
            )
        except (OSError, ValueError) as exc:
            self._log.warning(
                "model_unload_failed", url=self._base_url, model=model, error=str(exc)
            )
            return False
        self._log.info("model_unloaded", url=self._base_url, model=model)
        return True
