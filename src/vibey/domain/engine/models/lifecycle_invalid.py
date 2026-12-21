# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.lifecycle_refused import LifecycleRefused


class LifecycleInvalid(LifecycleRefused):
    """What the device sent is not acceptable: a name, intake or reason that breaks the rules."""
