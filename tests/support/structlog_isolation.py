# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Puts structlog's global configuration back after each test.

The logging setup the CLIs run configures a level filter for the whole process. Left behind, it
drops `info` events before `capture_logs` sees them, so a later test on the same worker fails or
passes by what xdist scheduled before it.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator

import structlog


@contextlib.contextmanager
def restored_structlog() -> Iterator[None]:
    """Whatever is configured inside the block is undone when it ends."""
    configured = structlog.is_configured()
    saved = structlog.get_config()
    try:
        yield
    finally:
        if configured:
            structlog.configure(**saved)
        else:
            structlog.reset_defaults()
