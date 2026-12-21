# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class PolicyDocumentInterface(Protocol):
    """One broker policy, as the management API takes and reports it."""

    name: str

    apply_to: str

    definition: dict[str, object]

    def body(self) -> dict[str, object]: ...

    def matches(self, observed: object) -> bool:
        """Whether a policy read back from the broker is this one."""
        ...
