# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contracts behind the container launcher and its egress gate.

Mirror `container/egress_gate_lifecycle.py` and `container/engine_launcher.py` (ADR-0016).
Interfaces declare; they never consume.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GateEndpoint:
    """Where a container job reaches the gate: the internal network it joins, and the gate's
    `host:port` on that network."""

    network: str
    proxy: str
