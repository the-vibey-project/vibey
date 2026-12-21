# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_Pass` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.policy_outcome import PolicyOutcome
    from vibey.domain.engine.services.interfaces.reap_verdict_interface import ReapVerdictInterface


@runtime_checkable
class PassInterface(Protocol):
    def add(
        self,
        *,
        acted: tuple[ReapVerdictInterface, ...] = ...,
        surfaced: tuple[ReapVerdictInterface, ...] = ...,
        cleared: tuple[ReapVerdictInterface, ...] = ...,
        policy: PolicyOutcome | None = ...,
        notes: tuple[str, ...] = ...,
        unreadable: tuple[str, ...] = ...,
    ) -> None: ...
