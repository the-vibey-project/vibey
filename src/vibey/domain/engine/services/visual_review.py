# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

from vibey.domain.engine.models.asset_decision import AssetDecision
from vibey.domain.engine.models.asset_intent import AssetIntent
from vibey.domain.engine.models.media_asset_state import MediaAssetState
from vibey.domain.engine.models.review_answer import ReviewAnswer
from vibey.domain.engine.models.review_answer_error import ReviewAnswerError
from vibey.domain.engine.services.interfaces.visual_review_interface import VisualReviewInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.asset_status import AssetStatus


class VisualReview(VisualReviewInterface):
    """The visual stage's review values (plan section 14.4): what a person decided about a
    generated asset, how a gate's answer is read into those decisions, how a regenerated
    asset's prompt is built from the feedback, and which assets still block ``BUILD``.

    Pure: no I/O. A decision is evidence and is never overwritten -- a regeneration is a new
    asset revision, and the decision about the old revision stays beside it.
    """

    ANSWER_KEY_ASSETS = "assets"

    ANSWER_KEY_DIRECTION = "direction"

    ANSWER_KEY_FEEDBACK = "feedback"

    ANSWER_KEY_ACCEPT_ALL = "accept_all"

    DIRECTION_REJECT = "reject"

    SETTLED_STATES = frozenset(
        {MediaAssetState.READY, MediaAssetState.BLOCKED, MediaAssetState.FAILED}
    )

    """Where an asset revision can wait for a person. Anything else is still being made."""

    @staticmethod
    def unresolved(statuses: Sequence[AssetStatus]) -> tuple[str, ...]:
        """Why each asset that is not accepted or waived still blocks the stage."""
        return tuple(status.reason() for status in statuses if not status.resolved)

    _DECISION_WORDS = {
        "accept": AssetDecision.ACCEPTED,
        "accepted": AssetDecision.ACCEPTED,
        "waive": AssetDecision.WAIVED,
        "waived": AssetDecision.WAIVED,
        "regenerate": AssetDecision.REGENERATE,
    }

    @staticmethod
    def parse_review_answer(
        answer: Mapping[str, object], asset_ids: Sequence[str], *, max_feedback_chars: int
    ) -> ReviewAnswer | ReviewAnswerError:
        """Read a gate's answer. An unknown asset or decision word is refused whole, so a typo
        never silently accepts or regenerates something else; an asset the answer does not
        mention is simply undecided."""
        nested = answer.get("answers")
        source: Mapping[str, object] = nested if isinstance(nested, Mapping) else answer
        known = set(asset_ids)
        intents: dict[str, AssetIntent] = {}

        if source.get(VisualReview.ANSWER_KEY_ACCEPT_ALL) is True:
            intents = {asset_id: AssetIntent(AssetDecision.ACCEPTED) for asset_id in asset_ids}

        named = source.get(VisualReview.ANSWER_KEY_ASSETS, {})
        if not isinstance(named, Mapping):
            return ReviewAnswerError(
                f"{VisualReview.ANSWER_KEY_ASSETS!r} must be an object keyed by asset id"
            )
        for asset_id, body in named.items():
            if asset_id not in known:
                return ReviewAnswerError(f"{asset_id!r} is not an asset of this review")
            if isinstance(body, str):
                body = {"decision": body}
            if not isinstance(body, Mapping):
                return ReviewAnswerError(f"{asset_id!r}: expected a decision word or an object")
            word = str(body.get("decision", "")).lower()
            decision = VisualReview._DECISION_WORDS.get(word)
            if decision is None:
                return ReviewAnswerError(
                    f"{asset_id!r}: {word!r} is not one of accept, regenerate or waive"
                )
            feedback = str(body.get(VisualReview.ANSWER_KEY_FEEDBACK, "")).strip()[
                :max_feedback_chars
            ]
            if decision is AssetDecision.REGENERATE and not feedback:
                return ReviewAnswerError(f"{asset_id!r}: a regeneration needs feedback to act on")
            intents[asset_id] = AssetIntent(decision, feedback)

        direction = str(source.get(VisualReview.ANSWER_KEY_DIRECTION, "")).lower()
        if direction not in ("", VisualReview.DIRECTION_REJECT):
            return ReviewAnswerError(
                f"{VisualReview.ANSWER_KEY_DIRECTION!r} can only be {VisualReview.DIRECTION_REJECT!r}"
            )
        return ReviewAnswer(
            intents=intents,
            reject_direction=direction == VisualReview.DIRECTION_REJECT,
            direction_feedback=str(source.get(VisualReview.ANSWER_KEY_FEEDBACK, "")).strip()[
                :max_feedback_chars
            ],
        )

    @staticmethod
    def revised_prompt(base_prompt: str, feedback: Sequence[str], *, max_chars: int) -> str:
        """The prompt for a regenerated revision: the manifest's prompt, then each earlier
        revision's feedback in order. Bounded -- a long review history keeps the newest
        feedback and drops the oldest, never the manifest's own prompt."""
        if not feedback:
            return base_prompt
        kept: list[str] = []
        used = 0
        for note in reversed(feedback):
            if used + len(note) > max_chars and kept:
                break
            kept.append(note[:max_chars])
            used += len(note)
        lines = "\n".join(f"- {note}" for note in reversed(kept))
        return f"{base_prompt}\n\nRevise to address this reviewer feedback:\n{lines}"
