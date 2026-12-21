# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `QueueReapReport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class QueueReapReportInterface(Protocol):
    @property
    def ok(self) -> bool:
        """Every source was read, and the broker policy -- where one was reconciled -- was read back as written."""
        ...

    def joined(self, other: QueueReapReportInterface) -> QueueReapReportInterface:
        """This part of a pass followed by `other`: every finding of both, in order."""
        ...
