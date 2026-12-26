# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TestHarnessNames` offers."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class TestHarnessNamesInterface(Protocol):
    def exchange(self) -> str: ...

    def request_queue(self) -> str: ...

    def routing_key(self) -> str: ...

    def dead_exchange(self) -> str: ...

    def dead_queue(self) -> str: ...
