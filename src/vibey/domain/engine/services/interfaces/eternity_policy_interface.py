# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Decides when ETERNITY lets a lane start. Pure: the caller brings readings and clock."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.eternity_decision import EternityDecision
    from vibey.domain.engine.models.eternity_envelope import EternityEnvelope
    from vibey.domain.engine.models.eternity_state import EternityState
    from vibey.domain.engine.models.host_reading import HostReading


@runtime_checkable
class EternityPolicyInterface(Protocol):
    def judge(
        self,
        state: EternityState,
        reading: HostReading,
        envelope: EternityEnvelope,
        now: float,
    ) -> EternityDecision:
        """Rest first, then the host's strain; else the lane may start."""
        ...

    def finished(
        self,
        state: EternityState,
        busy_seconds: float,
        envelope: EternityEnvelope,
        now: float,
    ) -> EternityState:
        """The rest a lane that ran `busy_seconds` earns at the duty cycle in force."""
        ...
