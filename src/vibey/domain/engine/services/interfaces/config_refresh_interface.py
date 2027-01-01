# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which stored settings a refresh may change, and when it must not."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.domain.engine.models.config_table_change import ConfigTableChange
    from vibey.domain.engine.models.phase import Phase
    from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase


class ConfigRefreshInterface(Protocol):
    def tables(self, requested: Sequence[str]) -> tuple[str, ...]:
        """The tables to refresh; raises `ConfigRefreshRefused` for one that may not be."""
        ...

    def changes(
        self,
        stored: Mapping[str, object],
        declared: Mapping[str, object],
        tables: Sequence[str],
    ) -> tuple[ConfigTableChange, ...]:
        """What making each named table match the declaration would change."""
        ...

    def held_back(
        self, stored: Mapping[str, object], declared: Mapping[str, object]
    ) -> tuple[str, ...]:
        """The dotted keys that differ in a table only partly refreshed, and stay as stored."""
        ...

    def merged(
        self, stored: Mapping[str, object], changes: Sequence[ConfigTableChange]
    ) -> dict[str, object]:
        """The stored settings with `changes` applied."""
        ...

    def commands(self, item: str, payload: Mapping[str, object]) -> tuple[tuple[str, str], ...]:
        """(item, command) for each verification command a job payload carries."""
        ...

    def blockers(
        self,
        *,
        phase: Phase | UnrecognizedPhase,
        cycle: int,
        max_cycles: int,
        stored: Mapping[str, object],
        changes: Sequence[ConfigTableChange],
        planned: Sequence[tuple[str, str]],
        leased: int,
        replan: bool,
        kept: Sequence[tuple[str, str]] = ...,
    ) -> tuple[str, ...]:
        """Why this refresh must not happen; empty when it may."""
        ...
