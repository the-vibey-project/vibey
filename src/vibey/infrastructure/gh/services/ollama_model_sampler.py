# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
import shutil
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from vibey.infrastructure.gh.services.interfaces.model_sampler_interface import (
    ModelSamplerInterface,
)

if TYPE_CHECKING:
    pass
from vibey.infrastructure.gh.models.model import Model
from vibey.infrastructure.gh.services.fit_support import FitSupport
from vibey.infrastructure.gh.services.interfaces.ollama_model_sampler_interface import (
    OllamaModelSamplerInterface,
)


class OllamaModelSampler(OllamaModelSamplerInterface, ModelSamplerInterface):
    """The model side of the fit, read from an Ollama runner — loaded or not.

    `/api/ps` lists only what is RESIDENT. Asked alone, it makes a model the runner holds
    on disk but has not loaded yet read exactly like a model the runner does not have, so
    every cold call — the first review after the runner idled its model out — would be
    refused at the floor for the wrong reason. A model that is not loaded is therefore
    looked for in `/api/tags`, which lists everything the runner holds, and its context
    length is read from `/api/show`'s model metadata. It comes back with `resident=False`,
    because its size is then the weights on disk: a lower bound, not a measurement.

    `None` is kept for exactly what it names — the runner does not hold this model, or
    could not be read at all — and never stands in for "not loaded right now".

    Where the runner is: `base_url`, else `VIBEY_OLLAMA_URL`, else `fallback_url` (see
    `resolve_base_url`). The transport is `curl`, as it always was here, so the sampler
    adds no dependency (#135: the sampler reads what the machine already publishes); `run`,
    `curl` and `which` are injectable so a test hands it exact responses without a socket.
    """

    def __init__(
        self,
        base_url: str | None = None,
        *,
        environ: Mapping[str, str] | None = None,
        fallback_url: str = FitSupport.DEFAULT_OLLAMA_URL,
        timeout_s: int = FitSupport.DEFAULT_OLLAMA_TIMEOUT_S,
        run: Callable[..., str] | None = None,
        curl: str | None = None,
        which: Callable[[str], str | None] | None = None,
    ) -> None:
        self.base_url = self.resolve_base_url(base_url, environ=environ, fallback=fallback_url)
        self._timeout_s = timeout_s
        self._run = run
        self._curl = curl
        self._which = which

    @staticmethod
    def resolve_base_url(
        explicit: str | None = None,
        *,
        environ: Mapping[str, str] | None = None,
        fallback: str = FitSupport.DEFAULT_OLLAMA_URL,
    ) -> str:
        """The runner to read: `explicit`, else `VIBEY_OLLAMA_URL`, else `fallback`.

        An empty value at any step counts as unset, which is how a shell spells it. The
        trailing slash is dropped so `http://host:11434/` and `http://host:11434` read the
        same endpoints.
        """
        env = os.environ if environ is None else environ
        return (explicit or env.get(FitSupport.OLLAMA_URL_ENV) or fallback).rstrip("/")

    def sample(self, name: str) -> Model | None:
        loaded = self._entry(self._request("/api/ps"), name)
        if loaded is not None:
            return Model(
                name=name,
                size_gb=round(float(loaded.get("size", 0)) / 1e9, 2),
                context_length=int(loaded.get("context_length", 0) or 0),
            )
        held = self._entry(self._request("/api/tags"), name)
        if held is None:
            return None
        # `model` is the current field and `name` the deprecated one older runners read; a
        # runner ignores whichever it does not know, so both are sent.
        show = self._request("/api/show", {"model": name, "name": name})
        return Model(
            name=name,
            size_gb=round(float(held.get("size", 0)) / 1e9, 2),
            context_length=self._stated_context(show),
            resident=False,
        )

    def _request(self, path: str, body: dict[str, str] | None = None) -> object:
        """The runner's JSON answer at `path` — a POST when there is a `body` — or `None`
        when there is no `curl`, no answer, or no JSON in it."""
        curl = self._curl or (self._which or shutil.which)("curl")
        if not curl:
            return None
        command = [curl, "-s", "-m", str(self._timeout_s)]
        if body is not None:
            command += ["-H", "Content-Type: application/json", "-d", json.dumps(body)]
        # `_run` is looked up here rather than bound at construction, so the module's own
        # runner stays the one default.
        raw = (self._run or FitSupport._run)(*command, f"{self.base_url}{path}")
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None

    @staticmethod
    # Any-valued: the runner's own JSON entry; `sample` coerces each field it reads.
    def _entry(data: object, name: str) -> dict[str, Any] | None:
        """The `models` entry naming this model, or `None`.

        A name without a tag also matches its `:latest`, because that is the model the
        runner itself resolves the bare name to. The tag is whatever follows the last `:`
        in the final path segment, so a registry port (`host:5000/model`) is not one.
        """
        if not isinstance(data, dict):
            return None
        names = {name}
        if ":" not in name.rsplit("/", 1)[-1]:
            names.add(f"{name}:latest")
        for entry in data.get("models", []) or []:
            if isinstance(entry, dict) and (
                entry.get("name") in names or entry.get("model") in names
            ):
                return entry
        return None

    @staticmethod
    def _stated_context(show: object) -> int:
        """The context length the model's own metadata states, or 0 when it states none.

        `model_info` keys it by architecture — `qwen2.context_length`,
        `llama.context_length` — so the architecture it names picks the key first, and any
        other `*.context_length` is the fallback for a runner that omits the name. Zero is
        the absence of a reading, exactly as a loaded model with no stated window reports.
        """
        info = show.get("model_info") if isinstance(show, dict) else None
        if not isinstance(info, dict):
            return 0
        preferred = info.get(f"{info.get('general.architecture')}.context_length")
        others = (value for key, value in info.items() if str(key).endswith(".context_length"))
        for value in (preferred, *others):
            if type(value) is int and value > 0:
                return value
        return 0
