# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of answering a repeat without running it. Interfaces declare; they never
consume."""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ReuseFastPathInterface(Protocol):
    async def answer(self, request: Any) -> Any:
        """A recorded `TestRunResult`, or None when the request must go to the instance."""
        ...
