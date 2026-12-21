# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CodexloopVerbosity` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.log_plan import LogPlan
    from vibey.domain.codexloop.models.verbosity import Verbosity


@runtime_checkable
class CodexloopVerbosityInterface(Protocol):
    @staticmethod
    def parse_verbosity(*, verbose: int = ..., quiet: bool = ...) -> Verbosity: ...

    @staticmethod
    def resolve_log_plan(
        *, verbose: int = ..., quiet: bool = ..., log_level: str | None = ...
    ) -> LogPlan:
        """Turn CLI flags into a logging plan."""
        ...
