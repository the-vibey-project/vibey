# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BootstrapRender` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.alert_record import AlertRecord


@runtime_checkable
class BootstrapRenderInterface(Protocol):
    @staticmethod
    def render_pending_alerts_html(records: list[AlertRecord]) -> str:
        """Render the pending-alerts digest fragment for inclusion in a daily email."""
        ...
