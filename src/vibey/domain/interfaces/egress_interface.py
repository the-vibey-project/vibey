# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract behind the egress allow-list.

Mirrors `vibey/domain/egress.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class EgressPolicyInterface(Protocol):
    @property
    def hosts(self) -> tuple[str, ...]:
        """The host patterns a container may reach; empty means none."""
        ...

    @property
    def allow_list(self) -> str:
        """The patterns as the egress gate reads them."""
        ...
