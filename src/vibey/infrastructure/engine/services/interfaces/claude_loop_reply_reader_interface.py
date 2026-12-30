# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Declares `ClaudeLoopReplyReader`: a session's JSON answer, or a stop."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.run_spec import RunSpec


@runtime_checkable
class ClaudeLoopReplyReaderInterface(Protocol):
    async def ask(self, spec: RunSpec, *, web_search: bool = ...) -> dict[str, object]: ...
