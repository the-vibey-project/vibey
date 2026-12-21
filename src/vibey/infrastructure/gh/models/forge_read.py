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
    """

    forge_class: str
    native_class: str
    observations: tuple[Observation, ...] = ()
    high_water: str | None = None
    problem: str = ""
