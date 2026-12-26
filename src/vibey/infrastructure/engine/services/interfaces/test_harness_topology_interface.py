# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TestHarnessTopology` offers."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class TestHarnessTopologyInterface(Protocol):
    def request_queue_arguments(self) -> dict[str, object]: ...

    async def declare(self) -> None: ...
