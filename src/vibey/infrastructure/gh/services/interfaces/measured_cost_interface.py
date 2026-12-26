# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from pathlib import Path


@runtime_checkable
class MeasuredCostInterface(Protocol):
    """The measured history of both lanes, and how it reads."""

    @property
    def paid_dollars(self) -> float | None: ...

    @property
    def generation_seconds(self) -> float | None: ...

    @property
    def window_seconds(self) -> float | None: ...

    @property
    def ledger(self) -> Path | None: ...

    @property
    def problems(self) -> tuple[str, ...]: ...

    def reason(self, value: float | None, unmeasured: str) -> str | None:
        """Why a lane's `value` is null, or `None` when it was measured."""
        ...

    def as_dict(self) -> dict[str, Any]: ...

    def describe(self) -> str: ...
