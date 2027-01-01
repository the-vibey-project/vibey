# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A dependency the database would not let vibey remove."""

from vibey.domain.engine.models.vibey_error import VibeyError


class DependencyRemovalRefused(VibeyError):
    """Nothing was changed."""
