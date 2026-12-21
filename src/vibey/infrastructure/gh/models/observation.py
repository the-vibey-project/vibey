# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.models.sample import Sample

if TYPE_CHECKING:
    pass


@dataclass(frozen=True)
class Observation:
    """One completed operation, contributing its own timing to the estimate."""

    payload_bytes: int
    elapsed_s: float
    concurrent: int

    @property
    def sample(self) -> Sample:
        """This observation as the shared estimator reads it: payload in KB against the
        seconds it took. The one conversion `estimate_from` and `vibey-gh estimate` both
        use, so the two can never disagree about what an observation says."""
        return Sample(x=self.payload_bytes / 1024, y=self.elapsed_s)
