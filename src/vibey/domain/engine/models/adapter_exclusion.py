# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.exclusion_reason import ExclusionReason


@dataclass(frozen=True, slots=True)
class AdapterExclusion:
    """Why one adapter of the pool could not take a job (ADR-0046 §2). ``capacity_state``
    names a capacity type by its class name only (non-negotiable 2: never a time or a
    credit count), and is set only for ``CIRCUIT_OPEN``."""

    engine_id: str
    reason: ExclusionReason
    capacity_state: str | None = None
    detail: str = ""

    def to_payload(self) -> dict[str, object]:
        return {
            "engine_id": self.engine_id,
            "reason": self.reason.value,
            "capacity_state": self.capacity_state,
            "detail": self.detail,
        }
