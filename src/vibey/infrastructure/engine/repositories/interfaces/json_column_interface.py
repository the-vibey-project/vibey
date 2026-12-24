# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JsonColumn` offers: the signatures of its public methods; interfaces declare, they never consume."""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class JsonColumnInterface(Protocol):
    def decode(self, value: object) -> Any:
        """The value as Python data, whether it arrived as JSON text or already decoded."""
        ...

    def mapping(self, value: object) -> dict[str, Any]:
        """`decode`, refusing anything but an object."""
        ...

    def optional_mapping(self, value: object) -> dict[str, Any] | None:
        """`mapping`, with `None` passed through."""
        ...

    def sequence(self, value: object) -> list[Any]:
        """`decode`, refusing anything but an array."""
        ...
