# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CompletionSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.structured_verdict import StructuredVerdict


@runtime_checkable
class CompletionSupportInterface(Protocol):
    @staticmethod
    def evaluate(
        *,
        structured: StructuredVerdict | None,
        output_text: str,
        done_marker: str = ...,
        cost_usd: float = ...,
        empty_turn_streak: int = ...,
        empty_turn_limit: int = ...,
        output_tokens: int = ...,
        marker_fallback: bool = ...,
    ) -> Any:
        """Decide what a single turn's outcome means for the overall task."""
        ...
