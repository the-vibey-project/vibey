# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ConsumerWrapper` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable

    from vibey.infrastructure.bootstrap.contracts.message_schema import MessageSchema
    from vibey.infrastructure.bootstrap.services.interfaces.message_processor_interface import (
        MessageProcessorInterface,
    )
    from vibey.infrastructure.bootstrap.services.interfaces.sb_receiver_protocol_interface import (
        SbReceiverProtocolInterface,
    )


@runtime_checkable
class ConsumerWrapperInterface(Protocol):
    @staticmethod
    def handle_message(
        receiver: SbReceiverProtocolInterface,
        msg: Any,
        processor: MessageProcessorInterface,
        *,
        schema: MessageSchema | None = ...,
        correlation_field: str = ...,
        extra_correlation_fields: tuple[str, ...] = ...,
        source: str = ...,
        lock_renewer: Any | None = ...,
        counter_namespace: str = ...,
        alert: Callable[..., None] | None = ...,
    ) -> tuple[bool, bool]:
        """Handle one received message end-to-end."""
        ...
