# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class InputStoreError(VibeyError):
    """A project's run input store, or a run's inputs folder in its worktree, could not be
    made, read or written: a folder that cannot be made, a symlink or other non-regular file
    where vibey keeps its own (never followed), a platform with no `O_NOFOLLOW`, an index line
    too long to append in one write, a short write, or an object whose bytes no longer match
    its digest (SP-LOOPS Phase 3). Nothing was added."""
