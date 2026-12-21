# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The driver's handoff brief and its no-loss gate (ADR-0070).

The driver is the Claude Code session steering the work. Its conversation lives in
Claude Code's transcript, not in vibey's ledger, so the driver's brief does not
restate it: it names the whole transcript -- path, line count and SHA-256 -- and the
repository state, and says what to do next. The gate then checks the brief against
the transcript as it stands, in the same three modes as every handoff
(handoff-protocol.md §6.4):

- **STRICT** -- the named digest must equal the transcript's digest now. A session
  still writing its last lines fails and is retried.
- **FULL_TRANSCRIPT** -- the transcript is copied into the worktree and the brief
  names the copy, whose digest must match. The receiving engine reads every line.
- **HUMAN** -- the handoff parks. Nothing is launched on a failed gate.

The same gate runs in both directions: failover (driver to sovereign engine) and
handback (sovereign engine to the same driver session).
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.domain.engine.models.driver_direction import DriverDirection
from vibey.domain.engine.services.interfaces.driver_brief_interface import DriverBriefInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.driver_brief_renderer import DriverBriefRenderer
    from vibey.domain.engine.services.driver_gate import DriverGate


@dataclass(frozen=True, slots=True)
class DriverBrief(DriverBriefInterface):
    direction: DriverDirection
    session_id: str
    cwd: str
    transcript_path: str
    transcript_digest: str
    transcript_lines: int
    branch: str
    head_sha: str
    dirty_paths: tuple[str, ...]
    next_action: str
    cause: str
    target: str
    effort: str
    last_message: str = ""
    transcript_copy: str | None = None
    commits_since: tuple[str, ...] = ()

    @classmethod
    @functools.cache
    def driver_gate(cls) -> DriverGate:
        from vibey.domain.engine.services.driver_gate import DriverGate

        return DriverGate()

    @classmethod
    @functools.cache
    def driver_brief_renderer(cls) -> DriverBriefRenderer:
        from vibey.domain.engine.services.driver_brief_renderer import DriverBriefRenderer

        return DriverBriefRenderer()
