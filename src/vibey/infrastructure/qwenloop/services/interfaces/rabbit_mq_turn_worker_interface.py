# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RabbitMqTurnWorker` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
        InferenceServerInterface,
    )
    from vibey.domain.qwenloop.models.server_info import ServerInfo


@runtime_checkable
class RabbitMqTurnWorkerInterface(Protocol):
    async def serve(self, server: InferenceServerInterface, info: ServerInfo) -> None: ...
