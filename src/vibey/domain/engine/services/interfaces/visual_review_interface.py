# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `VisualReview` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.review_answer import ReviewAnswer
    from vibey.domain.engine.models.review_answer_error import ReviewAnswerError
    from vibey.domain.engine.services.interfaces.asset_status_interface import AssetStatusInterface


@runtime_checkable
class VisualReviewInterface(Protocol):
    @staticmethod
    def unresolved(statuses: Sequence[AssetStatusInterface]) -> tuple[str, ...]:
        """Why each asset that is not accepted or waived still blocks the stage."""
        ...

    @staticmethod
    def parse_review_answer(
        answer: Mapping[str, object], asset_ids: Sequence[str], *, max_feedback_chars: int
    ) -> ReviewAnswer | ReviewAnswerError:
        """Read a gate's answer. An unknown asset or decision word is refused whole, so a typo never silently accepts or regenerates something else; an asset the answer does not mention is simply undecided."""
        ...

    @staticmethod
    def revised_prompt(base_prompt: str, feedback: Sequence[str], *, max_chars: int) -> str:
        """The prompt for a regenerated revision: the manifest's prompt, then each earlier revision's feedback in order. Bounded -- a long review history keeps the newest feedback and drops the oldest, never the manifest's own prompt."""
        ...
