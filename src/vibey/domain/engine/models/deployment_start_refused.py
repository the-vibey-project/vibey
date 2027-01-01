# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Deployment asked for a project that is neither new nor finished."""

from vibey.domain.engine.models.vibey_error import VibeyError


class DeploymentStartRefused(VibeyError):
    """Nothing was changed."""
