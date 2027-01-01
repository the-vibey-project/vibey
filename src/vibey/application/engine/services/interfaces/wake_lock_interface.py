# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from contextlib import AbstractAsyncContextManager
from typing import Protocol, runtime_checkable


@runtime_checkable
class WakeLockInterface(Protocol):
    def held(self) -> AbstractAsyncContextManager[None]:
        """Keeps the host from idle-sleeping while the block runs, where it can."""
        ...
