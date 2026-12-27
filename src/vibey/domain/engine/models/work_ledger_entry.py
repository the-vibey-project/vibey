# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WorkLedgerEntry:
    """Per work-thread status, keyed by ``causation_id`` -- the engine run
    that caused the verdict, and now the closest thing the event log has to a
    stable work-item identifier. It used to key on ``correlation_id``; that
    field is the *delivery's* id (domain/correlation.py) and is deliberately
    identical for every event of the delivery, so keying on it would collapse
    every work thread of a project into one row.

    This is a narrower projection than the full work_item table (which
    additionally tracks branch/worktree/verification state outside the
    ledger's vocabulary); it answers "is this thread of work done, and what's
    left" from replay alone."""

    causation_id: str
    complete: bool
    remaining_work: tuple[str, ...]
    last_seq: int
