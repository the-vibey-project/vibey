# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A settings refresh that would leave the project unable to build."""

from vibey.domain.engine.models.vibey_error import VibeyError


class ConfigRefreshRefused(VibeyError):
    """Nothing was changed."""
