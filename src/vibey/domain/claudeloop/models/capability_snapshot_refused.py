# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.claudeloop.models.autoclaude_error import AutoclaudeError


class CapabilitySnapshotRefused(AutoclaudeError):
    """Raised when the run's capability document (``--capabilities PATH``) is refused or
    cannot be read. The run never starts without it: ``claudeloop run`` exits 78, and the
    conductor's ``engine_misconfigured`` gate parks the job (SP-LOOPS Phase 4, R9).

    Deliberately not a ``ValueError``: a refused snapshot is a configuration failure, not a
    usage error, and must not fall into the exit-2 path. ``reason`` names the document's path
    and nothing the document holds. Declared by
    ``interfaces/class_contracts.py::CapabilitySnapshotRefusedInterface``."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason
