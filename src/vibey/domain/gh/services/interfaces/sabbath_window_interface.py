# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.domain.gh.services.interfaces.rest_window_interface import RestWindowInterface


class SabbathWindowInterface(Protocol):
    """Decides whether 8.i holds an instant."""

    @property
    def enabled(self) -> bool: ...

    @property
    def configured(self) -> bool: ...

    def window_for(self, friday: date) -> RestWindowInterface: ...

    def hold(self, at: datetime) -> RestWindowInterface | None:
        """The window holding `at`, or None when the caller may proceed."""
        ...

    def is_resting(self, at: datetime) -> bool: ...

    def next_resume(self, at: datetime) -> datetime: ...
