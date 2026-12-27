# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.adapter_exclusion import AdapterExclusion


@dataclass(frozen=True, slots=True)
class PaidFallbackDeclaration:
    """What a paid selection declares (ADR-0046 §2, sub-doctrine 8.a): the paid engine
    chosen, how it was invoked, and every sovereign adapter the pool held with the reason
    each could not take the job. ``loop_id`` and ``rule`` are fixed: this record only ever
    fires when the loop is paidloop, and the rule it enforces never changes."""

    engine_id: str
    invocation: str
    sovereign: tuple[AdapterExclusion, ...]
    loop_id: str = "paidloop"
    rule: str = "sub-doctrine 8.a"

    def __post_init__(self) -> None:
        if self.invocation not in {"subprocess", "service"}:
            raise ValueError(
                f"PaidFallbackDeclaration.invocation must be 'subprocess' or 'service', "
                f"got {self.invocation!r}"
            )

    def to_payload(self) -> dict[str, object]:
        return {
            "loop_id": self.loop_id,
            "engine_id": self.engine_id,
            "invocation": self.invocation,
            "sovereign_adapters": [exclusion.to_payload() for exclusion in self.sovereign],
            "rule": self.rule,
        }
