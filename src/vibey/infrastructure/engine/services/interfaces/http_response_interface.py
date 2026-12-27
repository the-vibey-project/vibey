# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What an adapter reads of an HTTP answer."""

from collections.abc import Iterator
from typing import Protocol, runtime_checkable


@runtime_checkable
class HttpResponseInterface(Protocol):
    status: int

    def read(self) -> bytes: ...

    def __iter__(self) -> Iterator[bytes]:
        """The body line by line, for a streamed answer."""
        ...

    def __enter__(self) -> "HttpResponseInterface": ...

    def __exit__(self, *exc: object) -> None: ...
