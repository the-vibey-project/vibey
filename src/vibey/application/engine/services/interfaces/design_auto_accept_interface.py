# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.design_auto_accept_report import DesignAutoAcceptReport


@runtime_checkable
class DesignAutoAcceptInterface(Protocol):
    """Accepts one project's finished DESIGN spec for an operator who said to."""

    async def run(self, project_id: UUID | None = ...) -> DesignAutoAcceptReport:
        """One sweep: accept when DESIGN has settled, say what it is waiting for if not."""
        ...
