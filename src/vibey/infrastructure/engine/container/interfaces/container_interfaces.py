# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contracts behind the container launcher and its egress gate.

Mirror `container/egress_gate_lifecycle.py` and `container/engine_launcher.py` (ADR-0016).
Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

from vibey.domain.engine.engine import IsolationLevel


@dataclass(frozen=True, slots=True)
class GateEndpoint:
    """Where a container job reaches the gate: the internal network it joins, and the gate's
    `host:port` on that network."""

    network: str
    proxy: str


@runtime_checkable
class EgressGateLifecycleInterface(Protocol):
    async def ensure(self) -> GateEndpoint:
        """Bring the gate up on a verified `--internal` network, or raise. Safe to repeat."""
        ...

    async def stop(self) -> None:
        """Remove the gate container, then the network it made."""
        ...


@runtime_checkable
class EngineLauncherInterface(Protocol):
    @property
    def level(self) -> IsolationLevel:
        """The isolation this launcher gives a run: `container` or `vm`, never `worktree`."""
        ...

    async def wrap(
        self, argv: Sequence[str], *, run_id: str, worktree: Path, env: Mapping[str, str]
    ) -> list[str]:
        """The `docker run` command that runs `argv` in a container. The docker client is
        started with `env` too, which is where a secret's value comes from (`-e NAME`)."""
        ...

    async def kill(self, run_id: str) -> None:
        """Remove the container of one run, if it is still there."""
        ...


@runtime_checkable
class OrphanReaperInterface(Protocol):
    async def reap(self) -> int:
        """Remove the containers and networks of workers that no longer exist; how many."""
        ...
