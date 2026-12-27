# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class AbandonmentRefused(VibeyError):
    """The project cannot be abandoned from where it stands: it is done -- finished, a
    different ending from abandoned -- or in a phase with no edge to abandoned, or in a
    phase this vibey does not know. Nothing was changed."""
