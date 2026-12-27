# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Azure application port and mutation consent contracts (Milestone 10 task 10.4)."""

from __future__ import annotations


class MutationNotAuthorizedError(Exception):
    """Raised when an Azure mutation is requested without verified consent."""
