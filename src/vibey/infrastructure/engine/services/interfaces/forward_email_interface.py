# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ForwardEmail` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.stdlib_smtp_connector_interface import (
        StdlibSmtpConnectorInterface,
    )


@runtime_checkable
class ForwardEmailInterface(Protocol):
    @classmethod
    def stdlib_smtp(cls) -> StdlibSmtpConnectorInterface: ...
