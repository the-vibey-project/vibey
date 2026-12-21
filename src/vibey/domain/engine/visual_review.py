# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The visual stage's review values (plan section 14.4): what a person decided about a
generated asset, how a gate's answer is read into those decisions, how a regenerated
asset's prompt is built from the feedback, and which assets still block ``BUILD``.

Pure: no I/O. A decision is evidence and is never overwritten -- a regeneration is a new
asset revision, and the decision about the old revision stays beside it.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from vibey.domain.engine.media import MediaAssetRecord, MediaAssetState

ANSWER_KEY_ASSETS = "assets"
ANSWER_KEY_DIRECTION = "direction"
ANSWER_KEY_FEEDBACK = "feedback"
ANSWER_KEY_ACCEPT_ALL = "accept_all"
DIRECTION_REJECT = "reject"

SETTLED_STATES = frozenset({MediaAssetState.READY, MediaAssetState.BLOCKED, MediaAssetState.FAILED})
"""Where an asset revision can wait for a person. Anything else is still being made."""


class AssetDecision(StrEnum):
    ACCEPTED = "accepted"
    WAIVED = "waived"
    REGENERATE = "regenerate"


@dataclass(frozen=True, slots=True)
class MediaDecisionRecord:
    """One person's decision about one revision of one asset."""

    asset_id: str
    revision: int
    decision: AssetDecision
    feedback: str = ""

    def to_data(self) -> dict[str, Any]:
        return {
            "asset_id": self.asset_id,
            "revision": self.revision,
            "decision": self.decision.value,
            "feedback": self.feedback,
        }

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "MediaDecisionRecord":
        """A stored decision; a missing or malformed field is a ``ValueError``, never a guess."""
        try:
            revision = data["revision"]
            if type(revision) is not int:
                raise ValueError(f"expected a whole number, got {revision!r}")
            return cls(
                asset_id=str(data["asset_id"]),
                revision=revision,
                decision=AssetDecision(str(data["decision"])),
                feedback=str(data.get("feedback", "")),
            )
        except (KeyError, TypeError) as exc:
            raise ValueError(f"unreadable media decision record: {exc!r}") from exc


@dataclass(frozen=True, slots=True)
class AssetStatus:
    """An asset as the review sees it: its newest revision and the decision on that revision."""

    asset_id: str
    record: MediaAssetRecord | None
    decision: MediaDecisionRecord | None

    @property
    def revision(self) -> int:
        """The revision this status is about; `0` before any exists."""
        return 0 if self.record is None else self.record.revision

    @property
    def location(self) -> str:
        """Where a reviewer finds it: its file, or why there is none."""
        if self.record is None:
            return "not generated"
        return (
            self.record.artifact_path
            or f"{self.record.state.value}: {self.record.detail or 'no file'}"
        )

    @property
    def settled(self) -> bool:
        return self.record is not None and self.record.state in SETTLED_STATES

    @property
    def resolved(self) -> bool:
        """Accepted or waived *at the newest revision*: an accepted revision 1 does not
        cover a revision 2 that exists because someone asked for another."""
        return self.decision is not None and self.decision.decision is not AssetDecision.REGENERATE

    @property
    def undecided(self) -> bool:
        return self.settled and self.decision is None

    def reason(self) -> str:
        if self.record is None:
            return f"{self.asset_id}: not generated"
        if self.record.state not in SETTLED_STATES:
            return f"{self.asset_id}: still being generated ({self.record.state.value})"
        if self.decision is None:
            return f"{self.asset_id}: revision {self.record.revision} awaits a decision"
        return f"{self.asset_id}: revision {self.record.revision} was sent for regeneration"


def unresolved(statuses: Sequence[AssetStatus]) -> tuple[str, ...]:
    """Why each asset that is not accepted or waived still blocks the stage."""
    return tuple(status.reason() for status in statuses if not status.resolved)


@dataclass(frozen=True, slots=True)
class AssetIntent:
    """What the answer asked for one asset, before the bounds are applied."""

    decision: AssetDecision
    feedback: str = ""


@dataclass(frozen=True, slots=True)
class ReviewAnswer:
    intents: Mapping[str, AssetIntent]
    reject_direction: bool = False
    direction_feedback: str = ""


@dataclass(frozen=True, slots=True)
class ReviewAnswerError:
    detail: str


_DECISION_WORDS = {
    "accept": AssetDecision.ACCEPTED,
    "accepted": AssetDecision.ACCEPTED,
    "waive": AssetDecision.WAIVED,
    "waived": AssetDecision.WAIVED,
    "regenerate": AssetDecision.REGENERATE,
}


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

    if source.get(ANSWER_KEY_ACCEPT_ALL) is True:
        intents = {asset_id: AssetIntent(AssetDecision.ACCEPTED) for asset_id in asset_ids}

    named = source.get(ANSWER_KEY_ASSETS, {})
    if not isinstance(named, Mapping):
        return ReviewAnswerError(f"{ANSWER_KEY_ASSETS!r} must be an object keyed by asset id")
    for asset_id, body in named.items():
        if asset_id not in known:
            return ReviewAnswerError(f"{asset_id!r} is not an asset of this review")
        if isinstance(body, str):
            body = {"decision": body}
        if not isinstance(body, Mapping):
            return ReviewAnswerError(f"{asset_id!r}: expected a decision word or an object")
        word = str(body.get("decision", "")).lower()
        decision = _DECISION_WORDS.get(word)
        if decision is None:
            return ReviewAnswerError(
                f"{asset_id!r}: {word!r} is not one of accept, regenerate or waive"
            )
        feedback = str(body.get(ANSWER_KEY_FEEDBACK, "")).strip()[:max_feedback_chars]
        if decision is AssetDecision.REGENERATE and not feedback:
            return ReviewAnswerError(f"{asset_id!r}: a regeneration needs feedback to act on")
        intents[asset_id] = AssetIntent(decision, feedback)

    direction = str(source.get(ANSWER_KEY_DIRECTION, "")).lower()
    if direction not in ("", DIRECTION_REJECT):
        return ReviewAnswerError(f"{ANSWER_KEY_DIRECTION!r} can only be {DIRECTION_REJECT!r}")
    return ReviewAnswer(
        intents=intents,
        reject_direction=direction == DIRECTION_REJECT,
        direction_feedback=str(source.get(ANSWER_KEY_FEEDBACK, "")).strip()[:max_feedback_chars],
    )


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
