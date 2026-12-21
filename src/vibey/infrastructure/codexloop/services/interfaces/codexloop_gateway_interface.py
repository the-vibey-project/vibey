# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CodexloopGateway` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.codexloop.services.interfaces.codex_app_server_gateway_interface import (
        CodexAppServerGatewayInterface,
    )


@runtime_checkable
class CodexloopGatewayInterface(Protocol):
    @staticmethod
    async def probe_app_server_transport(
        *, cwd: Path, argv: Sequence[str] | None = ..., env: Mapping[str, str] | None = ...
    ) -> tuple[CodexAppServerGatewayInterface | None, str | None]:
        """Capability probe. Returns ``(gateway, None)`` or ``(None, reason)``."""
        ...
