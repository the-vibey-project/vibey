# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class StateSync:
    """StateSyncService: one database and its `vibey-state` branch, kept the same (ADR-0086).

    One sync is one cycle:

    1. read the branch's head, and the commit this database last agreed with (its base);
    2. read this database whole, and merge it with the head against the base;
    3. on any conflict, stop: nothing is written at either end, and every conflict is named;
    4. apply the merge here, in one transaction that checks each row is still what was read;
    5. record the head as the base: this database now holds everything the head held;
    6. push the merge if it differs from the head, moving the branch only if it is still at
       the head, and record the pushed commit as the base.

    A database that changed under step 4, or a branch that moved under step 6, starts the
    cycle again; the base recorded in step 5 keeps the second merge three-way, so what was
    just pulled is never mistaken for a change made here. Each step writes only what differs,
    so a cycle with nothing new writes nothing, and a cycle that died anywhere is completed by
    the next one (10.g: the watermark moves only once what it marks is durable).
    """

    ATTEMPTS = 5
