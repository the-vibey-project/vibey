# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Protocol, runtime_checkable


@runtime_checkable
class GateExcerptInterface(Protocol):
    def of(self, stdout: str, stderr: str, *, limit: int = ...) -> str:
        """The part of a gate's output that says what failed, within about `limit`
        characters a stream: pytest's summary and failures where it printed them, else the
        tail of each stream."""
        ...
