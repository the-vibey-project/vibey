# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final

from vibey.domain.engine.models.lifecycle_conflict import LifecycleConflict
from vibey.domain.engine.models.lifecycle_failed import LifecycleFailed
from vibey.domain.engine.models.lifecycle_invalid import LifecycleInvalid
from vibey.domain.engine.models.lifecycle_refused import LifecycleRefused
from vibey.domain.engine.models.lifecycle_unavailable import LifecycleUnavailable
from vibey.infrastructure.engine.controllers.interfaces.lifecycle_interface import (
    LifecycleInterface,
)
from vibey.infrastructure.engine.models.hub_command_result import HubCommandResult


class Lifecycle(LifecycleInterface):
    """Start, pause, resume and unwind a project for a device that holds `run` (ADR-0091).

    The hub owns no write of its own (ADR-0067). Each of these is what `vibey new`, `retry`, `recover`
    and `abandon` already do, so this runs those, on this host, exactly as a person at its terminal
    would, and reads the JSON the CLI prints. It cannot drift from them and cannot route around a
    check they make: the checkout hold, the Sabbath, the runtime config's own refusals.

    A device never names a path. The host declares `[hub] projects_root`; a project's folder is
    `<projects_root>/<name>`, made here, and with no `projects_root` nothing can be started from a
    device at all (the default).

    Declared by `interfaces/lifecycle_interface.py` and
    `application/hub/interfaces/lifecycle_interface.py::ProjectLifecycleInterface`.
    """

    COMMAND_SECONDS: Final = 120.0

    """How long one `vibey` command may run before the hub gives up on it."""

    EXIT_USAGE: Final = 2

    EXIT_HELD: Final = 3

    EXIT_RESTING: Final = 75

    """`vibey`'s own exit codes: a usage error, a checkout a live project holds, and the Sabbath."""

    SHOWN_CHARS: Final = 600

    """How much of a failed command's own words a device is shown."""

    @staticmethod
    def refusal(command: str, result: HubCommandResult) -> LifecycleRefused:
        """The refusal a failed `vibey` command is, read from its exit code, in its own words."""
        said = (result.stderr.strip() or result.stdout.strip() or f"vibey {command} failed")[
            : Lifecycle.SHOWN_CHARS
        ]
        if result.code == Lifecycle.EXIT_RESTING:
            return LifecycleUnavailable(said)
        if result.code in (Lifecycle.EXIT_HELD, 1):
            return LifecycleConflict(result.stdout.strip()[: Lifecycle.SHOWN_CHARS] or said)
        if result.code == Lifecycle.EXIT_USAGE:
            return LifecycleInvalid(said)
        return LifecycleFailed(said)
