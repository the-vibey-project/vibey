# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Position:
    """Where the previous accepted announcement stopped, as a commit (10.g).

    `sha` is set exactly when the position is known. Otherwise `reason` says why, and
    `structural` says which kind of not-knowing it is. True: the history ANSWERED and holds
    no usable position (the first announcement ever, nothing accepted inside what the API
    will page through), so this run re-anchors, says so, and is recorded. False: the history
    could not be read, so nothing is recorded and the next run reads the same span again.
    """

    sha: str | None
    reason: str = ""
    structural: bool = False
