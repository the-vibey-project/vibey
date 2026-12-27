# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.interfaces.approval_verdict_interface import (
    ApprovalVerdictInterface,
)


@dataclass(frozen=True)
class ApprovalVerdict(ApprovalVerdictInterface):
    """Implements `ApprovalVerdictInterface`, structurally: the interface declares its fields
    as read-only properties, and a frozen dataclass inheriting them could not set its own."""

    number: int
    head: str
    refusals: tuple[str, ...]

    @property
    def granted(self) -> bool:
        return not self.refusals

    def report(self) -> str:
        from vibey.infrastructure.gh.services.approval_check import ApprovalCheck

        at = self.head or "an unknown head"
        if not self.granted:
            lines = [f"{ApprovalCheck._PROG}: #{self.number} at {at}: REFUSED"]
            lines += [f"  - {reason}" for reason in self.refusals]
            return "\n".join(lines)
        return (
            f"{ApprovalCheck._PROG}: #{self.number} at {at}: every condition of [unattended_approval] holds.\n"
            f"  Approve with --head {self.head} --approve, which re-checks every condition and\n"
            "  submits nothing if any fails or the head has moved."
        )
