# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchOutboxWriter` offers: the signatures of its public methods; interfaces declare, they never consume.

The connection and the dispatch are typed `Any`: an interface imports no third party, and
nothing outside `models/` or `contracts/`.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DispatchOutboxWriterInterface(Protocol):
    async def write(self, conn: Any, dispatch: Any, *, key_suffix: str = "") -> bool: ...
