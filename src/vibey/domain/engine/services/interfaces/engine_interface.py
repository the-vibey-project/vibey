# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Engine` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterable
from types import MappingProxyType
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.unrecognized_engine_id import UnrecognizedEngineId
    from vibey.domain.engine.services.interfaces.stored_value_parser_interface import (
        StoredValueParserInterface,
    )


@runtime_checkable
class EngineInterface(Protocol):
    @classmethod
    def paid_default_engine(cls) -> EngineId: ...

    @classmethod
    def expand_loop_keywords(cls, names: Iterable[str]) -> tuple[str, ...]: ...

    @classmethod
    def renamed_engines(cls) -> MappingProxyType[EngineId, str]: ...

    @classmethod
    def engine_id_parser(cls) -> StoredValueParserInterface[EngineId, UnrecognizedEngineId]: ...
