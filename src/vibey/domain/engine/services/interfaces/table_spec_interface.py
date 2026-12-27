# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TableSpec` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.conflict_rule import ConflictRule


@runtime_checkable
class TableSpecInterface(Protocol):
    def with_rule(self, rule: ConflictRule) -> TableSpecInterface:
        """This table under another rule; refuses one its table cannot take."""
        ...
