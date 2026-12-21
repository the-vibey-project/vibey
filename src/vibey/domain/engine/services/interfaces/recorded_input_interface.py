# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RecordedInput` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.run_input_interface import RunInputInterface


@runtime_checkable
class RecordedInputInterface(Protocol):
    def matches(self, row: RunInputInterface) -> bool: ...

    def same_input(self, other: RecordedInputInterface) -> bool: ...

    def describe(self) -> str: ...
