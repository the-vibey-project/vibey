# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.approval_verdict_interface import (
        ApprovalVerdictInterface,
    )


@runtime_checkable
class ApprovalCheckInterface(Protocol):
    """Applies the operator's grant to one pull request and refuses on anything unproven."""

    def evaluate(self, number: int, head: str | None = ...) -> ApprovalVerdictInterface:
        """Judge pull request `number` against every condition of the grant. With `head`, a
        pull request whose head is anything else is refused, so what was examined is what is
        approved. Never raises: a failure to read is a refusal (12.f)."""
        ...

    def run(
        self, number: int, head: str | None = ..., approve: bool = ..., body: str | None = ...
    ) -> int:
        """Print the verdict and return the command's exit status: 0 granted, 1 refused.

        With `approve`, and only when every condition held for the pinned `head`, submit ONE
        approving review pinned to that commit and return 0 only if the forge recorded it.
        `approve` without `head` is refused before anything is read; a refusal submits
        nothing. This is the only write the approver needs, so it is the only one it gets."""
        ...
