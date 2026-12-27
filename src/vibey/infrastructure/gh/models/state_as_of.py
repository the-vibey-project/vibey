# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class StateAsOf:
    """What a snapshot says an object looked like at a moment, or why it cannot say.

    Three answers, never two: `found` carries the record; `before-first-record` means the
    object was recorded, but every record is later than the moment; `unknown-object` means
    the snapshot holds no record of it at all. None of them says the object did not exist or
    was deleted, because a snapshot sees neither: a record means "this state, first seen
    then". `last_capture` is when the most recent capture began, so a reader can see how
    stale "as of" is.
    """

    status: str
    native_id: str = ""
    record: Mapping[str, Any] | None = None
    last_capture: str | None = None
