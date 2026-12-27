# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Which ledger events are records about the queue. Declares only."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class QueueRecordPolicyInterface(Protocol):
    """Tells a record about one job apart from an event about the project."""

    def describes_a_job(self, kind: object) -> bool:
        """True when an event of this kind, as the enum or as its text, records the queue.

        Its `phase` and `cycle` are then the job's, which may trail the project's: a
        reader deriving where the project stands must not take them.
        """
        ...
