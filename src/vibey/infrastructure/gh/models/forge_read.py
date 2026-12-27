# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

type Observation = tuple[str, Mapping[str, Any]]


@dataclass(frozen=True)
class ForgeRead:
    """What one walk of one artifact class found, or why it could not look.

    `problem` is empty exactly when the forge answered. A class the forge could not be asked
    about carries no observations and a sentence saying why, so that "could not look" can
    never be written down as "there was nothing".

    `high_water` is the latest update time among what was walked, in the forge's own clock,
    for a class that can be resumed from a moment; `None` for one that cannot, or when the
    walk returned nothing.

    `hold` is the earliest moment a later capture of this class must still walk from, because
    something walked was not finished (a workflow run still in progress); `None` when nothing
    holds the class's cursor back.
    """

    forge_class: str
    native_class: str
    observations: tuple[Observation, ...] = ()
    high_water: str | None = None
    problem: str = ""
    hold: str | None = None
