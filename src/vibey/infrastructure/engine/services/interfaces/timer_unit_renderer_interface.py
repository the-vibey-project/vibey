# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Mirrors `vibey/infrastructure/driver/timer_units.py` (ADR-0016). Declares only."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.supervised_service import SupervisedService


@runtime_checkable
class TimerUnitRendererInterface(Protocol):
    def label(self, cwd: str) -> str: ...

    def launchd(self, *, argv: Sequence[str], cwd: str, interval_seconds: int) -> str: ...

    def systemd(
        self, *, argv: Sequence[str], cwd: str, interval_seconds: int
    ) -> tuple[str, str]: ...

    def launchd_service(
        self, service: SupervisedService, *, path_env: str, restart_seconds: int
    ) -> str:
        """A launchd agent that starts `service` at load and restarts it after a failure
        (`on-failure`) or any exit (`always`, `KeepAlive` true), at most once per
        `restart_seconds`. Raises ValueError for a value no property list can carry."""
        ...

    def systemd_service(
        self,
        service: SupervisedService,
        *,
        path_env: str,
        restart_seconds: int,
        start_limit_interval_seconds: int = ...,
        start_limit_burst: int = ...,
    ) -> str:
        """A systemd user service that restarts `service` after a failure, or after any exit
        (`always`, with the start limit when both are positive). An `on-failure` unit is
        rendered as it always was. Raises ValueError for a value no unit can carry."""
        ...
