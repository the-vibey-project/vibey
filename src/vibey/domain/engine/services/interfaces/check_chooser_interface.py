# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CheckChooser` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.check_choice import CheckChoice
    from vibey.domain.engine.models.declared_runner import DeclaredRunner


@runtime_checkable
class CheckChooserInterface(Protocol):
    def choose(
        self,
        *,
        explicit: Sequence[str],
        declared: DeclaredRunner,
        exists: Callable[[str], bool],
        read: Callable[[str], str | None],
        missing: Callable[[tuple[str, ...]], tuple[str, ...]],
    ) -> CheckChoice:
        """The commands that will prove the work, and what to tell the session."""
        ...
