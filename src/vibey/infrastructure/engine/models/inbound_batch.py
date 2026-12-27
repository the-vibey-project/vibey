# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What one look at a chat surface found (#1513)."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.engine.models.inbound_message import InboundMessage


@dataclass(frozen=True)
class InboundBatch:
    messages: tuple[InboundMessage, ...]
    # The position to ask from next time (sub-doctrine 10.g): never a timestamp.
    watermark: str
    # Channels where the surface left messages out, so this batch is not the whole gap.
    truncated: tuple[str, ...] = ()
