# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one thing a span-emitting sink needs from the family's telemetry manager."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SpanFactoryInterface(Protocol):
    def create_span(self, name: str, attributes: dict[str, Any] | None = None) -> Any:
        """A started span to end, or None when no tracer is configured."""
        ...
