# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Openai` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class OpenaiInterface(Protocol):
    @staticmethod
    def register_pricing(
        deployment_substring: str, *, input_per_1k: float, output_per_1k: float
    ) -> None: ...

    @staticmethod
    def record_usage(deployment: str, prompt_tokens: int, completion_tokens: int) -> None:
        """Record one call. Best-effort, never raises."""
        ...

    @staticmethod
    def record_rate_limit_event(
        deployment: str, source: str, alert: Callable[..., None] | None = None
    ) -> None:
        """Mark a rate-limit-hit event + fire an ERROR alert (deduped)."""
        ...

    @staticmethod
    def acquire(
        deployment: str,
        estimated_tokens: int,
        timeout: float | None = ...,
        *,
        alert: Callable[..., None] | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        """Soft TPM cap. No-op when ``AI_TPM_LIMIT`` is unset/0."""
        ...

    @staticmethod
    def usage_snapshot() -> dict[str, Any]:
        """Returns by_deployment + totals with windowed metrics."""
        ...

    @staticmethod
    def check_thresholds_and_alert() -> dict[str, Any]:
        """Compare windowed metrics against env thresholds; fire alerts on breach."""
        ...

    @staticmethod
    def reset_state() -> None:
        """Test-only. Refuses unless AZURE_BOOTSTRAP_ALLOW_RESET=1."""
        ...
