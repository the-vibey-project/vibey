# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.reap_source import ReapSource


@dataclass(frozen=True, slots=True)
class QueueDepth:
    """One queue, as measured once."""

    queue: str
    ready: int
    unacked: int
    consumers: int | None
    """None when the backend cannot say: PostgreSQL knows no workers, only leases."""

    oldest_ready_age_seconds: float | None
    """How long the oldest ready item has been ready; None when it cannot be measured
    (a message published without a timestamp). Unmeasured is not old (10.f)."""

    dead_letter: bool = False
    owned: bool = False
    """Whether vibey owns the queue. A reaper acts only on what vibey owns; everything
    else on a shared broker -- Plane's Celery queues -- is surfaced and left alone."""

    source: ReapSource = ReapSource.BROKER
    kind: str = ""
    """The broker's queue type (`classic`, `quorum`, `stream`), where it reports one. A
    quorum queue reports no head-message timestamp, so its ready age is never measured
    (#1108 review finding 12)."""
