# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind the state sync.

Mirrors `vibey/domain/state_sync.py` (ADR-0016, ADR-0086). Interfaces declare; they never
consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class CanonicalJsonInterface(Protocol):
    """One encoding per JSON value, with numbers kept exact."""

    def dumps(self, value: Any) -> str: ...

    def loads(self, text: str | bytes) -> Any: ...
