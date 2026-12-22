# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A cloud adapter refuses a scope for another provider."""

from __future__ import annotations


class ScopeProviderMismatchError(Exception):
    """Raised when a cloud adapter is handed a target scope for another provider."""
