# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class BillingUsageInterface(Protocol):
    """Cumulative usage, including every dimension the billing brake can see."""

    @property
    def elapsed_seconds(self) -> float | None: ...

    @property
    def dollars(self) -> float | None: ...

    @property
    def turn_completed_events(self) -> int | None: ...

    @property
    def budget_turns(self) -> int | None: ...

    @property
    def ledger_events(self) -> int | None: ...

    @property
    def phase_transition_events(self) -> int | None: ...

    @property
    def capacity_rejections(self) -> int | None: ...

    @property
    def handoffs(self) -> int | None: ...

    @property
    def tool_invocations(self) -> int | None: ...

    @property
    def file_edits(self) -> int | None: ...

    @property
    def artifacts_produced(self) -> int | None: ...

    @property
    def generation_seconds(self) -> float | None: ...

    def as_dict(self) -> dict[str, object]: ...
