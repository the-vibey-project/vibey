# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.lifecycle_refused import LifecycleRefused


class LifecycleConflict(LifecycleRefused):
    """The request is fine but the host's state refuses it: a folder or checkout is taken."""
