# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What is resident and what it costs (8.g, #661): Ollama's `/api/ps`, sampled by the
worker's ticker."""

from __future__ import annotations

import asyncio
import json
import math
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Final
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.infrastructure.engine.services.interfaces.ollama_residency_sampler_interface import (
    OllamaResidencySamplerInterface,
)
from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
    UrlOpenerInterface,
)
from vibey.infrastructure.engine.services.ollama_chat import OllamaChat


class OllamaResidencySampler(OllamaResidencySamplerInterface):
    """One measurement per resident model, and always one counting them."""

    RESIDENT: Final = "ollama:resident"

    def __init__(
        self,
        base_url: str,
        *,
        clock: ClockInterface,
        opener: UrlOpenerInterface = urllib.request.urlopen,
        timeout: int = 5,
        instance: str = "",
        ids: Callable[[], UUID] = uuid4,
        enabled: Callable[[], bool] = lambda: True,
    ) -> None:
        cleaned = base_url.strip().rstrip("/")
        parts = urllib.parse.urlsplit(cleaned)
        if parts.scheme not in OllamaChat._HTTP_SCHEMES or not parts.netloc:
            # The value is never echoed: a URL can carry `user:token@`.
            raise ConfigError(
                OllamaChat.OLLAMA_URL_ENV,
                "the local model endpoint must be an http(s) URL with a host "
                "(the value is not shown: a URL can carry credentials)",
            )
        self._url = f"{cleaned}/api/ps"
        self._clock = clock
        self._opener = opener
        self._timeout = timeout
        self._instance = instance
        self._ids = ids
        self._enabled = enabled

    @property
    def name(self) -> str:
        return "ollama.ps"

    async def collect(self) -> tuple[Measurement, ...]:
        """Nothing while no local engine is on; any failure propagates to the ticker."""
        if not self._enabled():
            return ()
        body = await asyncio.to_thread(self._get)
        now = self._clock.now()
        models = body.get("models") if isinstance(body, dict) else None
        if not isinstance(models, list):
            raise ValueError("Ollama /api/ps returned no models list")
        found = [
            measurement
            for entry in models
            if isinstance(entry, Mapping) and (measurement := self._resident(entry, now))
        ]
        total = self._measurement(self.RESIDENT, (Reading(Metric.COUNT, len(found)),), now)
        return (*found, total)

    def _get(self) -> object:
        # Not `OllamaResidency` (doctor): it answers with a line of prose and folds every failure
        # into "no server", where the ticker needs the entries and needs the failure.
        # The scheme was checked at construction, and the URL never changes.
        request = urllib.request.Request(self._url)  # nosec B310 - scheme checked above
        with self._opener(request, timeout=self._timeout) as response:
            return json.loads(response.read())

    def _resident(self, entry: Mapping[object, object], now: datetime) -> Measurement | None:
        name = entry.get("name") or entry.get("model")
        if not (
            isinstance(name, str)
            and name.strip()
            and len(name) <= MeasuredSubject.MAX_NAME_CHARS
            and all(c >= " " for c in name)
        ):
            return None
        readings = tuple(
            Reading(metric, value)
            for metric, key in ((Metric.MEMORY_BYTES, "size"), (Metric.VRAM_BYTES, "size_vram"))
            if not isinstance(value := entry.get(key), bool)
            and isinstance(value, int | float)
            and math.isfinite(value)
            and value >= 0
        )
        return self._measurement(name, readings, now)

    def _measurement(self, name: str, readings: tuple[Reading, ...], now: datetime) -> Measurement:
        return Measurement(
            measurement_id=self._ids(),
            subject=MeasuredSubject(SubjectKind.MODEL, name),
            outcome=MeasuredOutcome.SAMPLED,
            started_at=now,
            ended_at=now,
            readings=readings,
            instance=self._instance,
        )
