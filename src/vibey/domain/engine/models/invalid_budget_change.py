# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class InvalidBudgetChange(VibeyError):
    """A requested change to a project's caps is not one vibey can make: a value that is
    not a cap (dollars must be a finite number above zero, turns a whole number above
    zero), a request that names no cap, or an actor label that cannot be recorded.
    Nothing was changed and nothing was recorded."""
