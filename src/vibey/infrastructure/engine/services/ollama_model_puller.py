# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import shutil
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any

from vibey.domain.engine.services.interfaces.pull_progress_interface import PullProgressInterface
from vibey.domain.engine.services.pull_progress import PullProgress
from vibey.infrastructure.engine.models.model_install_result import ModelInstallResult
from vibey.infrastructure.engine.models.ollama_pull import OllamaPull
from vibey.infrastructure.engine.models.ollama_unavailable import OllamaUnavailable
from vibey.infrastructure.engine.services.interfaces.ollama_model_puller_interface import (
    OllamaModelPullerInterface,
)
from vibey.infrastructure.engine.services.ollama_models import OllamaModels


class OllamaModelPuller(OllamaModelPullerInterface):
    """Declared by `OllamaModelPullerInterface`. The opener, `which`, the clock and the
    progress reporter are seams, not settings: tests hand in doubles (ADR-0016)."""

    def __init__(
        self,
        base_url: str = OllamaModels.DEFAULT_OLLAMA_URL,
        *,
        opener: Callable[..., Any] = urllib.request.urlopen,
        which: Callable[[str], str | None] = shutil.which,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        wait_seconds: float = OllamaPull.DEFAULT_WAIT_SECONDS,
        read_timeout_seconds: float = OllamaPull.DEFAULT_READ_TIMEOUT_SECONDS,
        progress: Callable[[], PullProgressInterface] = PullProgress,
    ) -> None:
        parts = urllib.parse.urlsplit(base_url)
        if parts.scheme not in OllamaPull._HTTP_SCHEMES or not parts.hostname:
            raise ValueError(
                f"{OllamaPull.OLLAMA_URL_ENV} must be an http(s) URL with a host, not {base_url!r}"
            )
        self._base = base_url.rstrip("/")
        self._opener = opener
        self._which = which
        self._sleep = sleep
        self._monotonic = monotonic
        self._wait = wait_seconds
        self._read_timeout = read_timeout_seconds
        self._progress = progress

    def install(self, tag: str, say: Callable[[str], None], size: str | None) -> ModelInstallResult:
        if not self._answering():
            return ModelInstallResult(False, False, self._unreachable())
        try:
            installed = OllamaModels(self._base, opener=self._opener).installed()
        except OllamaUnavailable as exc:
            return ModelInstallResult(
                False, False, f"{exc}; run `{OllamaPull.RETRY_COMMAND}` again"
            )
        names = {model.tag for model in installed}
        if tag in names or (
            OllamaPull._LATEST not in tag and f"{tag}{OllamaPull._LATEST}" in names
        ):
            return ModelInstallResult(
                True, False, f"{tag} is already in the Ollama at {self._base}; nothing to pull"
            )
        weight = (
            f"a download of {size}" if size else "its size is not known until Ollama reports it"
        )
        say(f"Pulling {tag} into the Ollama at {self._base}: {weight}.")
        problem = self._pull(tag, say)
        if problem is not None:
            return ModelInstallResult(
                False,
                False,
                f"the pull of {tag} failed: {problem}. Run `{OllamaPull.RETRY_COMMAND}` again; Ollama "
                "keeps the parts it finished",
            )
        return ModelInstallResult(True, True, f"{tag} is in the Ollama at {self._base}")

    def _answering(self) -> bool:
        started = self._monotonic()
        while True:
            request = urllib.request.Request(f"{self._base}/api/version")  # nosec B310 - http(s) checked
            try:
                with self._opener(request, timeout=OllamaPull._PROBE_TIMEOUT_SECONDS) as response:
                    json.loads(response.read())
                return True
            except (OSError, ValueError):
                if self._monotonic() - started >= self._wait:
                    return False
                self._sleep(OllamaPull._POLL_SECONDS)

    def _unreachable(self) -> str:
        if self._which("ollama") is None:
            return (
                f"Ollama is not installed here (no `ollama` on PATH, and nothing answered at "
                f"{self._base}). Install it -- macOS: `brew install ollama && brew services "
                f"start ollama`, or the app from {OllamaPull.OLLAMA_DOWNLOAD_PAGE}; Linux: the installer "
                f"on {OllamaPull.OLLAMA_DOWNLOAD_PAGE} -- then run `{OllamaPull.RETRY_COMMAND}` again"
            )
        return (
            f"Ollama is installed but nothing answered at {self._base} within "
            f"{self._wait:g}s. Start it (`ollama serve`, `brew services start ollama`, or open "
            f"the Ollama app), then run `{OllamaPull.RETRY_COMMAND}` again; {OllamaPull.OLLAMA_URL_ENV} names "
            "another server"
        )

    def _pull(self, tag: str, say: Callable[[str], None]) -> str | None:
        """None when Ollama said success; otherwise why not."""
        request = urllib.request.Request(  # nosec B310 - http(s) checked in __init__
            f"{self._base}/api/pull",
            data=json.dumps({"model": tag, "stream": True}).encode(),
            headers={"Content-Type": "application/json"},
        )
        progress = self._progress()
        succeeded = False
        try:
            with self._opener(request, timeout=self._read_timeout) as response:
                for raw in response:
                    if not raw.strip():
                        continue
                    event = json.loads(raw)
                    if "error" in event:
                        return str(event["error"])
                    line = progress.line(event)
                    if line is not None:
                        say(f"  {line}")
                    succeeded = succeeded or event.get("status") == "success"
        except (OSError, ValueError) as exc:
            return str(exc)
        return None if succeeded else "the stream ended before Ollama said success"
