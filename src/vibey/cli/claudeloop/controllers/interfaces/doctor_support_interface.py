# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DoctorSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DoctorSupportInterface(Protocol):
    @staticmethod
    def doctor(ctx: Any, profile: str | None = ...) -> None:
        """Pre-flight checks before starting a long unattended run: Claude Code installed and authenticated, configured MCP servers, working-directory safety — and, for a local backend profile, that it answers, has every model the profile names, and that those models make real tool calls. Run this BEFORE `run`/`resume`, not instead of them."""
        ...
