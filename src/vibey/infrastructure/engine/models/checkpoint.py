# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class Checkpoint:
    """The ULTRA checkpoint (ADR-0063): after a done verdict, everything in the item's
    worktree is committed on its branch, so the next pass -- which re-creates the worktree
    from that branch -- starts from this pass's work rather than losing it.

    Git runs through the clean-environment executor every worktree operation uses, as vibey
    itself: the commit is vibey's record of the pass, whoever the engine was.
    """

    _IDENTITY: Final = ("-c", "user.name=vibey", "-c", "user.email=vibey@localhost")
