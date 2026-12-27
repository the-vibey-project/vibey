# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams over one BUILD run's capability snapshot (SP-LOOPS Phase 4, Task 8; R1, R9, R10).

`LoopCapabilitiesInterface` is what BUILD consumes: prepare a run's snapshot, release it when the
run ends, and sweep what a crashed worker left. The two below it are what the service consumes
and the infrastructure layer implements: the person's marketplace store (its lock, its roots and
its snapshot folder) and the remover of run folders. Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.prepared_capabilities import PreparedCapabilities
    from vibey.application.engine.contracts.prune_report import PruneReport
    from vibey.application.engine.contracts.run_web_access import RunWebAccess


@runtime_checkable
class LoopCapabilitiesInterface(Protocol):
    def prepare(
        self, *, project_config: Path | None, folders: Sequence[Path]
    ) -> PreparedCapabilities:
        """Resolves one run's snapshot and writes its document. The bundle is the person's own
        `[loops]`, narrowed by `project_config`'s `disable` (the worktree's `vibey.toml`, the
        only project input; every other key it carries is dropped, logged and returned as a
        notice, never recorded). It resolves against the person's lock and roots only -- a
        locked tree, never the network -- writes `capabilities.json` naming `folders` (the run's
        input folder, when it has one) into the run's own 0700 folder, and returns the counts.
        Synchronous: BUILD calls it off the event loop. Raises `CapabilityResolutionError` (an
        unlocked or changed marketplace says which `vibey loops marketplace update` to run; a
        lock that cannot be read is one too), `ConfigError` for a `[loops]` table that cannot be
        read, or `SnapshotDocumentError` when the document cannot be written; on any of them no
        run folder is left behind."""
        ...

    def grant_web(self, prepared: PreparedCapabilities, web: RunWebAccess) -> PreparedCapabilities:
        """Gives a run that holds a web grant its `vibey-web` MCP connector (SP-LOOPS Phase 6,
        Task 6; R3): the run's document is read back strictly and rewritten whole, in one step,
        with exactly one more local server after the person's own, and the counts returned say
        one more local server. A run with no grant is returned as it is, its document untouched.
        A person's own server already named `vibey-web`, or a document that cannot be read or
        rewritten, leaves the document as it was and is logged (the error by its class alone);
        this never raises for them, since a run is never stopped for want of search.
        Synchronous and small: BUILD calls it beside opening the run's web access."""
        ...

    def release(self, prepared: PreparedCapabilities) -> None:
        """Removes the run's folder, and only it, when its run has ended however it ended
        (R10). A folder that cannot be removed is logged by name and left for the sweep; this
        never raises for it."""
        ...

    def sweep(self) -> PruneReport:
        """Removes run folders untouched for longer than `max([loops] snapshot_max_age_days,
        the engine run deadline + 1 hour)`, so no running session's snapshot is ever taken
        (R10). Raises `ConfigError` for a person's `[loops]` that cannot be read."""
        ...
