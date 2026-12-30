# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Defer:
    retry_at: datetime
    detail: str
    capacity: bool = False
    """True only when the deferral is a real engine capacity signal.
    Caught live: verify-repair waits are also Defers, and recording them
    as capacity rejections opened both engines' circuits and stalled the
    whole project. Only a capacity-classed Defer may open a circuit."""
    capacity_state: str | None = None
    """The real capacity state name when known (`auth_failed`,
    `credits_exhausted`, `window_exhausted`, or the domain class name).
    `None` means the state was not carried through, in which case the
    recorder falls back to `WindowExhausted(resets_at=retry_at)` — the
    pre-existing behaviour. An `auth_failed` / `AuthenticationFailed`
    state records as `AuthenticationFailed` (circuit OPEN, no probe),
    so the next selection rotates away from this engine instead of
    re-queuing the same Forbidden loop."""
    waiting: bool = False
    """Ordinary waiting, such as for an item this one builds on. Nothing went wrong, so
    the job's `last_error` is left as it was."""
