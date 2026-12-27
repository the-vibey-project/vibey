# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest


@dataclass(frozen=True, slots=True)
class EngineFailoverReaction:
    """What a paid engine's capacity rejection led to, as the job's handler sees it."""

    result: str
    """`none` (not a failover's business), `skipped` (a failover is configured but cannot
    run -- `detail` says why), `failed_over`, `already` or `parked`."""
    detail: str = ""
    gate: HumanGateRequest | None = None
    """The gate that replaces the job's Defer when the no-loss gate ended in HUMAN."""
