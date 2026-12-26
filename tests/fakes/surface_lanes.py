# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A surface lane client that records its calls and answers from a script."""

from __future__ import annotations

from collections.abc import Mapping

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.infrastructure.engine.services.interfaces.latency_recorder_interface import (
    LatencyRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
    SurfaceLaneClientInterface,
)


class RecordingSurfaceLaneClient(SurfaceLaneClientInterface):
    """Scripted answers are used in order and the last repeats; an exception is raised."""

    def __init__(self) -> None:
        self.calls: list[tuple[SurfaceName, str, dict[str, object], str | None]] = []
        self.script: dict[tuple[SurfaceName, str], list[object]] = {}
        self.closed = False

    async def call(
        self,
        surface: SurfaceName,
        operation: str,
        arguments: Mapping[str, object],
        *,
        idempotency_key: str | None = None,
    ) -> object:
        self.calls.append((surface, operation, dict(arguments), idempotency_key))
        answers = self.script.get((surface, operation))
        if not answers:
            return None
        answer = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(answer, BaseException):
            raise answer
        return answer

    async def ping(self, surface: SurfaceName) -> Mapping[str, object]:
        return {"surface": surface.value, "instance": "fake"}

    async def close(self) -> None:
        self.closed = True


class RecordingLatencyRecorder(LatencyRecorderInterface):
    """Keeps each `(operation, seconds, error)` it is given."""

    def __init__(self) -> None:
        self.recorded: list[tuple[str, float, bool]] = []

    def record(self, operation: str, seconds: float, *, error: bool) -> None:
        self.recorded.append((operation, seconds, error))
