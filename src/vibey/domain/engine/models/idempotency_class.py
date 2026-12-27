# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


class IdempotencyClass(StrEnum):
    """What a replayed request does, which decides how the client may retry it."""

    READ = "read"
    """It changes nothing, so replaying it is harmless."""
    OVERWRITE = "overwrite"
    """It writes a value to a key; writing it again leaves the same state."""
    NATIVE = "native"
    """The platform de-duplicates on a key the client supplies."""
    GUARDED = "guarded"
    """The platform does not de-duplicate, so the lane guards it with a recorded key."""
