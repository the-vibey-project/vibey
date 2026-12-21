# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class LifecycleRefused(VibeyError):
    """A project could not be started, paused, resumed or unwound through the hub, and why.

    Never a traceback to a device: each subclass reads as one HTTP status, and its message is
    the plain sentence a person is shown."""
