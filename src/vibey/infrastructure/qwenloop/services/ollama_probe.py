# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whether a local Ollama is running at its default address.

With nothing configured, a running Ollama is qwenloop's default backend (#388): it
serves this era's default model (sub-doctrine 8.d) and needs nothing downloaded twice.
"""

from __future__ import annotations

import urllib.request
from collections.abc import Callable
from typing import Any

from vibey.domain.qwenloop.services.config_support import ConfigSupport
from vibey.infrastructure.qwenloop.services.interfaces.ollama_probe_interface import (
    OllamaProbeInterface,
)


class OllamaProbe(OllamaProbeInterface):
    DEFAULT_OLLAMA_VERSION_URL = (
        ConfigSupport.DEFAULT_ENDPOINT_BASE_URL.removesuffix("/v1") + "/api/version"
    )

    def __init__(
        self,
        url: str = DEFAULT_OLLAMA_VERSION_URL,
        *,
        opener: Callable[..., Any] = urllib.request.urlopen,
        timeout_seconds: float = 2.0,
    ) -> None:
        # The opener is a seam, not a setting: tests hand in a double instead of
        # patching urllib (ADR-0016).
        self._url = url
        self._opener = opener
        self._timeout_seconds = timeout_seconds

    def available(self) -> bool:
        try:
            with self._opener(self._url, timeout=self._timeout_seconds) as response:
                return bool(response.status == 200)
        except (OSError, ValueError):
            # URLError and HTTPError are OSErrors; a refused, slow or failing Ollama
            # is simply not the default backend this time.
            return False
