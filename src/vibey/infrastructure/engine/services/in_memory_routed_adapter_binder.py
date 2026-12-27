# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory implementation of the routed adapter binder port (ADR-0046 §3)."""

from __future__ import annotations

from collections.abc import Mapping

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.application.engine.services.interfaces.routed_adapter_binder_interface import (
    RoutedAdapterBinderInterface,
)
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.infrastructure.engine.services.interfaces.in_memory_routed_adapter_binder_interface import (
    InMemoryRoutedAdapterBinderInterface,
)


class InMemoryRoutedAdapterBinder(
    InMemoryRoutedAdapterBinderInterface, RoutedAdapterBinderInterface
):
    """The adapter scripted for the routed engine id, recording every bind. An engine with no
    scripted adapter raises `KeyError`, as a binder without its descriptor would fail."""

    def __init__(self, adapters: Mapping[str, EngineAdapterInterface]) -> None:
        self._adapters = dict(adapters)
        self.binds: list[tuple[RunRouted, JobRecord]] = []

    def bind(self, routed: RunRouted, *, job: JobRecord) -> EngineAdapterInterface:
        self.binds.append((routed, job))
        return self._adapters[routed.engine_id or ""]
