# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.recorded_input_interface import RecordedInputInterface
from vibey.domain.engine.services.run_input import RunInput


@dataclass(frozen=True, slots=True)
class RecordedInput(RecordedInputInterface):
    """One add as the ledger records it. `name_digest` is None for an add recorded before
    names were, which matches a row of any name."""

    seq: int
    digest: str
    kind: RunInput.InputKind
    size: int
    name_digest: str | None

    def matches(self, row: RunInput) -> bool:
        return (
            row.digest == self.digest
            and row.kind == self.kind
            and row.size == self.size
            and (
                self.name_digest is None
                or RunInput.run_input_rule().name_digest(row.name) == self.name_digest
            )
        )

    def same_input(self, other: RecordedInput) -> bool:
        return (self.digest, self.kind, self.size, self.name_digest) == (
            other.digest,
            other.kind,
            other.size,
            other.name_digest,
        )

    def describe(self) -> str:
        return f"{self.kind} {self.digest} ({self.size} bytes)"
