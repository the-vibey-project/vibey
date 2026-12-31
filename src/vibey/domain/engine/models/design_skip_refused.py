# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A skip of DESIGN that would leave the project unable to build, or interrupt work."""

from vibey.domain.engine.models.vibey_error import VibeyError


class DesignSkipRefused(VibeyError):
    """Nothing was changed."""
