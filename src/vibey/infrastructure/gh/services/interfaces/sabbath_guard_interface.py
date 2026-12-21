# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams for keeping the Sabbath on this host (sub-doctrine 8.i; vibey ADR-0016)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.domain.gh.services.interfaces.rest_window_interface import RestWindowInterface
    from vibey.domain.gh.services.interfaces.sabbath_window_interface import SabbathWindowInterface
    from vibey.infrastructure.gh.services.interfaces.resolved_location_interface import (
        ResolvedLocationInterface,
    )


class SabbathGuardInterface(Protocol):
    """The window built for this machine, and whether it holds now."""

    def zone_name(self) -> str: ...

    def location(self) -> ResolvedLocationInterface | None: ...

    def window(self) -> SabbathWindowInterface: ...

    def hold(self, at: datetime | None = ...) -> RestWindowInterface | None: ...

    def describe(self) -> list[str]: ...
