# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.claudeloop.models.autoclaude_error import AutoclaudeError


class CapabilityFlagConflict(AutoclaudeError, ValueError):
    """Raised when one of claudeloop's own flags clashes with the run's capability snapshot:
    a ``--connector`` named like a snapshot MCP server, or ``--web-search`` while the snapshot
    switches the built-in web tools off (SP-LOOPS Phase 4, R12). A refusal, never a silent
    override; a ``ValueError`` as well, so it is a usage error (exit 2)."""
