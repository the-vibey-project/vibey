# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Literal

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


@dataclass(frozen=True, slots=True)
class UnitOutcome:
    """One supervised unit, what was done with it, and why (ADR-0101). `detail` is the
    machine's text (a service manager's answer, an OS error): shown to an editor, it goes
    through `UntrustedTextInterface`."""

    label: str
    path: str
    action: UnitAction
    detail: str = ""
