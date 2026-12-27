# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract behind how `vibey search` and `vibey fetch` may reach the web (SP-LOOPS Phase 6).

Mirrors `vibey/infrastructure/web/session.py::SessionWebAccess` (ADR-0016). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Literal, Protocol, runtime_checkable


@runtime_checkable
class SessionWebAccessInterface(Protocol):
    """A person in-process, a session through the hub, or a session with no web (and why)."""

    mode: Literal["person", "hub", "off"]

    hub_url: str

    token_file: Path | None

    reason: str

    @classmethod
    def from_environment(cls, environ: Mapping[str, str]) -> SessionWebAccessInterface:
        """The access the environment declares; never raises."""
        ...
