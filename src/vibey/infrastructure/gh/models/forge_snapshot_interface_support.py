# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

type Observation = tuple[str, Mapping[str, Any]]


class ForgeSnapshotInterfaceSupport:
    """The seams of a forge snapshot (vibey ADR-0016): read the forge, keep the records, run one.

    A snapshot is three jobs that change for different reasons, so each has its own seam. The
    READER asks one forge about one artifact class and says what it found — or, never the same
    thing, that it could not look. The STORE keeps what was found as append-only, hash-chained
    records and knows where each chain stands. The SNAPSHOT runs the capture: which classes,
    from which moment, and the manifest that says what happened to every class, including the
    ones nobody captured.

    Splitting them is what lets the later slices of vibey#136 land without touching the rest: a
    second forge is a second reader, and the vibey ledger writer is a second store.

    The three records below are the shapes those seams speak in. They are declared here rather
    than in `vibey.infrastructure.gh.services.forge_snapshot` so the interface names them without importing the module
    that implements it: naming a shape is declaring, not consuming.
    """

    STATE_FOUND = "found"

    STATE_BEFORE_FIRST = "before-first-record"

    STATE_UNKNOWN = "unknown-object"
