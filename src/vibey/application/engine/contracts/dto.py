# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Literal

type DoctorMark = Literal["PASS", "WARN", "FAIL", "UNKNOWN"]
type UnitAction = Literal[
    "created",
    "unchanged",
    "kept-differing",
    "updated",
    "loaded",
    "already-loaded",
    "restarted",
    "deferred",
    "waiting",
    "unloaded",
    "not-loaded",
    "removed",
    "absent",
    "failed",
]


class Dto:
    """The records the ACP agent's seams carry (SP-ACP). Value types only (ADR-0016 exempts them).

    Imports only `vibey.domain.engine`, so the `interfaces/` package may name these types.
    """

    """What a doctor check found: only `FAIL` fails `vibey doctor` and the bootstrap's doctor."""

    """What was done with one supervised unit: its file written (`created`, `updated`), found as
vibey renders it (`unchanged`) or left as the operator edited it (`kept-differing`); the unit
loaded, found loaded, restarted, left for later (`deferred`, `waiting`), unloaded or found not
loaded, its file removed or found gone (`absent`), or not (`failed`)."""
