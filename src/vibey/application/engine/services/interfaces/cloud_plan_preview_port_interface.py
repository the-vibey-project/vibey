# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The cloud protocol's read-only preview verb (ADR-0013: what-if before mutation, #506)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Sequence

    from vibey.domain.engine.models.normalized_resource_change import NormalizedResourceChange


@runtime_checkable
class CloudPlanPreviewPortInterface(Protocol):
    """A client that can say what `execute_plan` would change implements this beside
    `CloudClientPortInterface`. It never mutates and needs no consent. A client without it
    is reported as unable to preview, never guessed at (sub-doctrine 10.f)."""

    async def preview_plan(self, spec: Any) -> Sequence[NormalizedResourceChange]:
        """The normalized changes `execute_plan` would make for this spec; nothing is applied."""
        ...
