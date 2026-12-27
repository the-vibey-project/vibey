# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.bootstrap.models.transient_error import TransientError


class AuthenticationError(TransientError):
    """Token expired or RBAC denied.

    Marked transient because the cause is often token-cache staleness — retry
    with fresh credentials usually succeeds. Apps with hard auth failures can
    subclass and re-parent under ``UnrecoverableError`` (or register the
    subclass via :func:`register_unrecoverable`).
    """
