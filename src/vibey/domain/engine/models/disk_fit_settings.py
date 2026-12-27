# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The configurable margins of a disk-fit check (issue #1609)."""

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DiskFitSettings:
    reserve_bytes: int = 1024**3
    """Space left free on the filesystem after the write. 1 GiB unless declared."""
    headroom: float = 1.0
    """Multiplier on the declared size, for a source that unpacks or indexes to more
    than it downloads. 1.0 adds nothing."""

    def __post_init__(self) -> None:
        if self.reserve_bytes < 0:
            raise ValueError("the disk reserve cannot be negative")
        if not math.isfinite(self.headroom) or self.headroom < 1:
            raise ValueError("the disk headroom must be a finite factor of at least 1")
