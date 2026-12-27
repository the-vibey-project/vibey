# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gate_check import GateCheck
    from vibey.infrastructure.gh.models.gate_ladder import GateLadder


class GateLadderServiceInterface(Protocol):
    @property
    def ladder(self) -> GateLadder: ...

    def check_ids(self, level: str) -> tuple[str, ...]: ...

    def checks(self, level: str) -> tuple[GateCheck, ...]: ...

    def level_for(self, event: str, base_ref: str, *, integration: str, release: str) -> str: ...

    def applies(self, check: GateCheck, changed: Sequence[str] | None) -> bool: ...
