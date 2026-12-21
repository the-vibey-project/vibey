# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class InvalidAbandonment(VibeyError):
    """A request to abandon a project that vibey will not record: a reason that is empty,
    over-long or carries control or formatting characters, or a `--by` label that cannot
    be recorded. Nothing was changed."""
