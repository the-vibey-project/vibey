# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One declared exchange of the in-memory broker."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class _AmqpExchangeState:
    kind: str
    bindings: list[tuple[str, str]] = field(default_factory=list)  # (queue, binding key)
