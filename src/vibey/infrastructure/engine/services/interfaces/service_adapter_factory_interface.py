# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class ServiceAdapterFactoryInterface(Protocol):
    """One service-mode adapter per pool engine, built once at composition."""

    def build(self, pool: frozenset[EngineId]) -> Mapping[EngineId, EngineAdapterInterface]:
        """An adapter for every engine of `pool` that has a descriptor."""
        ...
