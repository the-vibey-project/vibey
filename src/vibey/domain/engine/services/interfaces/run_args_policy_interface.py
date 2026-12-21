# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the run-args policy (ADR-0046 *Security impact*).

Mirrors `vibey/domain/run_args_policy.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.run_request import RunRequest


@runtime_checkable
class RunArgsPolicyInterface(Protocol):
    """Decides whether a run request is safe to run on this loop."""

    def reason_to_reject(self, request: RunRequest, *, root: str) -> str | None: ...
