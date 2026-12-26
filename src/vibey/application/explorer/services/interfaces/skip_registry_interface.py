# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which projects are left alone."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.explorer.models.candidate import Candidate
    from vibey.domain.explorer.models.policy_verdict import PolicyVerdict


@runtime_checkable
class SkipRegistryInterface(Protocol):
    def is_skipped(self, repository: str) -> bool: ...

    def apply(self, candidate: Candidate, verdict: PolicyVerdict) -> bool:
        """True when the candidate may proceed. A refusal is recorded once, for good."""
        ...
