# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.lifecycle_refused import LifecycleRefused


class LifecycleUnavailable(LifecycleRefused):
    """The host has not allowed this, or is resting (the Sabbath window): try later or ask it."""
