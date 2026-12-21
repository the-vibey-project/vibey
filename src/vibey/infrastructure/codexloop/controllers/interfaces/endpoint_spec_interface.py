# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EndpointSpec` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class EndpointSpecInterface(Protocol):
    @staticmethod
    def discover_surface(
        *, roots: tuple[str, ...] | None = ..., client_cls: type = ...
    ) -> tuple[EndpointSpecInterface, ...]:
        """Return every SDK method under the given top-level resource roots."""
        ...

    @staticmethod
    def method_by_path(methods: Any) -> Mapping[str, EndpointSpecInterface]: ...

    @staticmethod
    def resolve_callable(method: Any, *, client_cls: type = ...) -> Any:
        """Resolve the unbound SDK method function for a discovered path."""
        ...
