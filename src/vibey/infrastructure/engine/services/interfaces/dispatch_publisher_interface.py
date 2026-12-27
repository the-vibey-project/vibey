# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Declares `DispatchPublisher`: one job dispatch to the broker, confirmed.

The dispatch is typed `Any`: an interface imports nothing outside `models/` or `contracts/`.
"""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DispatchPublisherInterface(Protocol):
    async def publish(self, dispatch: Any) -> None: ...
