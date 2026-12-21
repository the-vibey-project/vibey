# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the progress digest a person's agent narrates (ADR-0108).

Mirrors `vibey/domain/hub_digest.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.digest_event import DigestEvent
    from vibey.domain.engine.models.digest_gate import DigestGate
    from vibey.domain.engine.models.digest_job import DigestJob
    from vibey.domain.engine.models.digest_project import DigestProject


@runtime_checkable
class HubDigestInterface(Protocol):
    def compose(
        self,
        project: DigestProject | None,
        jobs: Sequence[DigestJob],
        events: Sequence[DigestEvent],
        gates: Sequence[DigestGate],
    ) -> dict[str, object]:
        """The digest document: a small structured summary and a `text` of a few plain
        sentences a host model can read out. Every string that came from the repository, a
        worker or the ledger is cleaned and capped on the way in; a gate that spends money
        names the host command (`vibey answer <gate id>`) because the agent cannot answer it.
        `project` is `None` when the hub has no project yet."""
        ...
