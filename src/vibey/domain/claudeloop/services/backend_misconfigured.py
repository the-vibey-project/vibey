# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.models.backend_support import BackendSupport
from vibey.domain.claudeloop.services.interfaces.backend_misconfigured_interface import (
    BackendMisconfiguredInterface,
)


@dataclass(frozen=True, slots=True)
class BackendMisconfigured(BackendMisconfiguredInterface):
    """Terminal — the backend, as configured, cannot serve this run, and neither
    waiting nor retrying will change that: it needs a human. Raised for a model
    the backend does not have (any backend), and on a local backend for one that
    is not answering at all, or one that failed to load the model (typically out
    of memory). ``reason`` is a short machine token; ``detail`` is the backend's
    own words."""

    reason: str
    detail: str = ""

    def describe(self) -> str:
        """The run's failure reason. Always starts with BACKEND_MISCONFIGURED_PREFIX
        (domain/backend.py) so the CLI can map it to its own exit status."""
        text = f"{BackendSupport.BACKEND_MISCONFIGURED_PREFIX} ({self.reason})"
        detail = " ".join(self.detail.split())
        return f"{text}: {detail}" if detail else text
