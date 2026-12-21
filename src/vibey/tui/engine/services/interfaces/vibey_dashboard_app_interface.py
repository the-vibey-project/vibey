# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `VibeyDashboardApp` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class VibeyDashboardAppInterface(Protocol):
    def compose(self) -> Any: ...

    def on_mount(self) -> None: ...

    def action_refresh(self) -> None: ...
