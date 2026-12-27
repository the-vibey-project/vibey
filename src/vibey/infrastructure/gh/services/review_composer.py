# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One review verdict from two lanes, saying which lane carried what.

Doctrine 8.a makes the sovereign path the preferred way to run, and #133 applies it to
pull-request review by splitting the work along the line `vibey.infrastructure.gh.services.review_contract` draws.
When the operator's own runner is up, a local model reviews the diff and carries the
diff-groundable half -- `pass`, `summary`, `findings`. The paid reviewer then answers only
the requires-wider-context half: the sixteen documentation-contract judgments, which need
the whole repository rather than a patch, plus `wider_summary` and `wider_findings` to say
what it found. It is no longer asked for the verdict on the diff at all.

Two answers are not a verdict. This module is where they become one, and it is the only
place that decides what "passed" means -- the workflow used to spell that out as a `jq`
expression listing the sixteen booleans by name, a second copy of the contract that would
have had to learn the split by hand.

The rules, per half:

- **diff-groundable, sovereign lane**: the local reviewer's own `pass`. A local verdict
  that declines with no finding is a decline, not a pass.
- **requires-wider-context, paid lane**: every judgment is exactly `true` and there are no
  findings. That is the rule the paid review has always been held to, and when the paid
  reviewer answers BOTH halves (`FULL`, the only shape when no sovereign lane carried
  anything) it is applied exactly as the old `jq` applied it, so that path is unchanged.

The combined `pass` is both halves passing. Whether automated repair may act on a failure
is a separate answer: repair is a paid agent editing the branch, and it acts on the paid
lane's findings only. A local model's finding is a lead for a human to verify -- the gate
already said so when that model was only a fallback -- so a failure carried by the
sovereign lane alone is never `repairable`.

With no paid review declared (sub-doctrine 8.b, `[pr_automation] paid_review = false`)
there is no paid answer at all: `NO_PAID`. The sovereign lane then answers the whole schema,
and its verdict is composed alone under the strictest reading of both halves -- its own
`pass`, every judgment exactly `true`, and no findings -- and only when the verdict says it
answered both halves. A diff-only verdict's documentation judgments are placeholders, and
reading them as answers is the one thing this module must never do.
"""

from __future__ import annotations

import functools
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from vibey.infrastructure.gh.services.interfaces.review_composer_interface import (
    ReviewComposerInterface,
)
from vibey.infrastructure.gh.services.interfaces.review_contract_port_interface import (
    ReviewContractPortInterface,
)
from vibey.infrastructure.gh.services.review_contract import ReviewContract


@dataclass(frozen=True)
class ReviewComposer(ReviewComposerInterface):
    """Composes the review verdict from the paid lane and, when it ran, the sovereign lane.

    The field names that play each role are constructor arguments, defaulting to the ones
    `REVIEW_CONTRACT` draws, so a repository with its own contract constructs its own
    composer rather than editing this one.
    """

    REVIEW_PARTS_FIELD = "review_parts"

    SOVEREIGN_LANE = "sovereign"

    PAID_LANE = "paid"

    FULL = "full"

    NO_PAID = "none"

    PAID_HALVES = (FULL, ReviewContract.REQUIRES_WIDER_CONTEXT, NO_PAID)

    PLACEHOLDER_SUMMARIES = frozenset(
        {
            "test",
            "testing",
            "ok",
            "okay",
            "n/a",
            "na",
            "none",
            "todo",
            "tbd",
            "summary",
            "lgtm",
            "...",
        }
    )

    MIN_SUMMARY_CHARS = 8

    @staticmethod
    def _count(value: object) -> int:
        """How many findings a field holds, for the job output and the gate's wording.

        Module-level, not a method: it reads no composer state, and both the full and the split
        paths call it on answers of either lane. A list is counted; anything else, including a
        missing field, is zero -- the schema makes every findings field an array, so the other
        shapes exist only in a malformed answer, whose pass/fail `_holds` decides separately.
        """
        return len(value) if isinstance(value, list) else 0

    contract: ReviewContractPortInterface = field(
        default_factory=lambda: ReviewContract.review_contract()
    )
    verdict_field: str = "pass"
    summary_field: str = "summary"
    findings_field: str = "findings"
    # Whether a sovereign-only failure may be handed to repair: true only where the
    # repository declares `[pr_automation.sovereign_repair] enabled` (#1400).
    sovereign_repair: bool = False

    def __post_init__(self) -> None:
        for role, name in (
            ("verdict", self.verdict_field),
            ("summary", self.summary_field),
            ("findings", self.findings_field),
        ):
            if name not in self.contract.diff_groundable:
                # Each of these is read from whichever lane carried the diff half. Naming a
                # field outside that half would read it from the wrong lane.
                raise ValueError(
                    f"the {role} field {name!r} must be in the diff-groundable half of the"
                    " review contract"
                )

    def compose(
        self,
        paid: Mapping[str, Any] | None,
        *,
        half: str,
        sovereign: Mapping[str, Any] | None = None,
        head_sha: str = "",
    ) -> dict[str, Any]:
        """The envelope the review job turns into its outputs.

        - `verdict`: what `record-review` persists for this head.
        - `structured`: what the repair agent is handed as the review result.
        - `carried`: every field of the verdict, mapped to the lane that answered it.
        - `halves`: each unit that was answered as a whole, with its lane, whether it
          passed, and how many findings it reported.
        - `findings`: the findings across every lane.
        - `repairable`: whether automated repair may act on this outcome.
        """
        if half == ReviewComposer.NO_PAID:
            if paid:
                raise ValueError(
                    "no paid review is declared, so there is no paid answer to compose; the"
                    " sovereign lane's verdict is the whole review"
                )
            if sovereign is None:
                raise ValueError(
                    "no paid review is declared, so the sovereign lane's whole-review verdict"
                    " is needed"
                )
            if not isinstance(sovereign, Mapping):
                raise TypeError(
                    f"the sovereign verdict must be a JSON object, not {type(sovereign).__name__}"
                )
            self._same_head(sovereign, head_sha)
            return self._sovereign_whole(sovereign, head_sha)
        if paid is None and half in (ReviewComposer.FULL, ReviewContract.REQUIRES_WIDER_CONTEXT):
            raise ValueError(f"the paid lane returned no answer to compose for the {half} review")
        if not isinstance(paid, Mapping):
            raise TypeError(f"the paid answer must be a JSON object, not {type(paid).__name__}")
        if half == ReviewComposer.FULL:
            return self._full(paid, head_sha)
        if half == ReviewContract.REQUIRES_WIDER_CONTEXT:
            if sovereign is None:
                raise ValueError(
                    "the paid lane answered only the requires-wider-context half, so the"
                    " sovereign lane's verdict is needed for the diff-groundable half"
                )
            if not isinstance(sovereign, Mapping):
                raise TypeError(
                    f"the sovereign verdict must be a JSON object, not {type(sovereign).__name__}"
                )
            self._same_head(sovereign, head_sha)
            return self._split(paid, sovereign, head_sha)
        raise ValueError(
            f"the paid half must be one of {', '.join(ReviewComposer.PAID_HALVES)}, not {half!r}"
        )

    def _same_head(self, sovereign: Mapping[str, Any], head_sha: str) -> None:
        """A sovereign verdict stamped with the head it reviewed is composed for that head
        alone, and one reviewed in parts must say which head its parts were cut from: a
        pass is only ever a pass on the exact head being gated."""
        reviewed = sovereign.get(ReviewContract.REVIEWED_HEAD_FIELD)
        if reviewed is None and ReviewComposer.REVIEW_PARTS_FIELD in sovereign:
            raise ValueError(
                "the sovereign verdict was reviewed in parts but names no head"
                f" ({ReviewContract.REVIEWED_HEAD_FIELD!r}), so it cannot be read as a verdict on {head_sha!r}"
            )
        if reviewed is not None and reviewed != head_sha:
            raise ValueError(
                f"the sovereign verdict reviewed {reviewed!r}, not the exact head {head_sha!r}"
            )

    def _holds(self, answer: Mapping[str, Any], findings_field: str) -> bool:
        """Every documentation judgment is exactly `true` and nothing was found.

        Exactly the `jq` this replaced: `.x == true` for each judgment, so a string
        `"true"` or a missing field fails, and `(.findings // []) | length == 0`, so an
        absent or null findings field passes.
        """
        judged = all(answer.get(name) is True for name in self.contract.requires_wider_context)
        return judged and not (answer.get(findings_field) or [])

    def _incomplete(
        self, answer: Mapping[str, Any], *, passed: bool, summary_field: str, findings_field: str
    ) -> str:
        """Why an answer is not a verdict at all, or "" when it is one.

        A verdict that fails with no finding, or that says nothing in its summary, carries
        no repair direction and is not evidence about the change (run 50537472049 answered
        `pass=false`, `complete=false`, summary "test", no findings, and was published as a
        failed review of the code). It is a retry within the existing attempt bound.
        """
        summary = answer.get(summary_field)
        text = summary.strip() if isinstance(summary, str) else ""
        if (
            len(text) < ReviewComposer.MIN_SUMMARY_CHARS
            or text.lower() in ReviewComposer.PLACEHOLDER_SUMMARIES
        ):
            return f"its {summary_field!r} is empty or a placeholder"
        if not passed and not ReviewComposer._count(answer.get(findings_field)):
            return "it failed the review but reported no finding to act on"
        return ""

    def _full(self, paid: Mapping[str, Any], head_sha: str) -> dict[str, Any]:
        # The review exactly as it was before the lanes split. `verdict` is what the old
        # `jq` produced: the answer, the head appended, and `pass` RECOMPUTED from the
        # judgments and the findings rather than taken from the model -- a reviewer's own
        # `pass` has never been trusted over its booleans. `structured` stays the raw
        # answer, as repair was always handed it.
        passed = self._holds(paid, self.findings_field)
        verdict = dict(paid)
        verdict["head_sha"] = head_sha
        verdict[self.verdict_field] = passed
        findings = ReviewComposer._count(paid.get(self.findings_field))
        incomplete = self._incomplete(
            paid,
            passed=passed,
            summary_field=self.summary_field,
            findings_field=self.findings_field,
        )
        if incomplete:
            verdict["incomplete"] = incomplete
        return {
            "half": ReviewComposer.FULL,
            "verdict": verdict,
            "structured": dict(paid),
            "carried": {name: ReviewComposer.PAID_LANE for name in self.contract.fields},
            "halves": {
                ReviewComposer.FULL: {
                    "lane": ReviewComposer.PAID_LANE,
                    "passed": passed,
                    "findings": findings,
                }
            },
            "findings": findings,
            "repairable": not passed and not incomplete,
            "incomplete": incomplete,
        }

    def _split(
        self, paid: Mapping[str, Any], sovereign: Mapping[str, Any], head_sha: str
    ) -> dict[str, Any]:
        diff_passed = sovereign.get(self.verdict_field) is True
        wider_passed = self._holds(paid, self.contract.wider_findings_field)
        diff_findings = ReviewComposer._count(sovereign.get(self.findings_field))
        wider_findings = ReviewComposer._count(paid.get(self.contract.wider_findings_field))

        # Every field in the schema's own key order, each taken from the lane that carried
        # it. A field the lane left out stays out rather than being invented as `null`.
        rank = {name: index for index, name in enumerate(self.contract.field_schemas)}
        names = sorted(
            self.contract.fields + self.contract.wider_report_fields,
            key=lambda name: rank.get(name, len(rank)),
        )
        carried: dict[str, str] = {}
        verdict: dict[str, Any] = {}
        for name in names:
            lane = (
                ReviewComposer.SOVEREIGN_LANE
                if name in self.contract.diff_groundable
                else ReviewComposer.PAID_LANE
            )
            carried[name] = lane
            source = sovereign if lane == ReviewComposer.SOVEREIGN_LANE else paid
            if name in source:
                verdict[name] = source[name]
        verdict[self.verdict_field] = diff_passed and wider_passed
        verdict["head_sha"] = head_sha
        # Persisted with the verdict, so a later evaluation of this head can tell a local
        # finding (re-review) from a paid one (repair) without re-deriving the split.
        verdict["carried"] = carried
        incomplete = self._incomplete(
            paid,
            passed=wider_passed,
            summary_field=self.contract.wider_summary_field,
            findings_field=self.contract.wider_findings_field,
        )
        if incomplete:
            verdict["incomplete"] = incomplete
        verdict["repairable"] = not wider_passed and not incomplete
        return {
            "half": ReviewContract.REQUIRES_WIDER_CONTEXT,
            "verdict": verdict,
            "structured": verdict,
            "carried": carried,
            "halves": {
                ReviewContract.DIFF_GROUNDABLE: {
                    "lane": ReviewComposer.SOVEREIGN_LANE,
                    "passed": diff_passed,
                    "findings": diff_findings,
                },
                ReviewContract.REQUIRES_WIDER_CONTEXT: {
                    "lane": ReviewComposer.PAID_LANE,
                    "passed": wider_passed,
                    "findings": wider_findings,
                },
            },
            "findings": diff_findings + wider_findings,
            "repairable": not wider_passed and not incomplete,
            "incomplete": incomplete,
        }

    def _sovereign_whole(self, sovereign: Mapping[str, Any], head_sha: str) -> dict[str, Any]:
        answered = sovereign.get(self.contract.scope_field)
        both = {ReviewContract.DIFF_GROUNDABLE, ReviewContract.REQUIRES_WIDER_CONTEXT}
        if not isinstance(answered, list) or set(answered) != both:
            # The one refusal this path exists for: a diff-only verdict carries `true` for
            # every documentation judgment as a SHAPE placeholder, and read as a whole review
            # it would pass sixteen judgments nobody made.
            raise ValueError(
                "the sovereign verdict did not answer both halves (its"
                f" {self.contract.scope_field!r} is {answered!r}), so it cannot stand for the"
                " whole review: a diff-only verdict's documentation judgments are placeholders,"
                " not answers"
            )
        passed = sovereign.get(self.verdict_field) is True and self._holds(
            sovereign, self.findings_field
        )
        findings = ReviewComposer._count(sovereign.get(self.findings_field))
        # Every field in the schema's own key order; one the reviewer left out stays out.
        verdict = {
            name: sovereign[name]
            for name in self.contract.field_schemas
            if name in self.contract.fields and name in sovereign
        }
        verdict[self.verdict_field] = passed
        verdict["head_sha"] = head_sha
        carried = {name: ReviewComposer.SOVEREIGN_LANE for name in self.contract.fields}
        verdict["carried"] = carried
        # A local model's finding is a lead, not a ruling, so a sovereign-only failure goes
        # to repair only where the repository has declared an open-weights repair (#1400),
        # and only when there is a finding to act on: a failure with none gives the repair
        # nothing to address, and is a person's to read.
        verdict["repairable"] = self.sovereign_repair and not passed and findings > 0
        return {
            "half": ReviewComposer.NO_PAID,
            "verdict": verdict,
            "structured": verdict,
            "carried": carried,
            "halves": {
                ReviewComposer.FULL: {
                    "lane": ReviewComposer.SOVEREIGN_LANE,
                    "passed": passed,
                    "findings": findings,
                }
            },
            "findings": findings,
            "repairable": verdict["repairable"],
            "incomplete": "",
        }

    @classmethod
    @functools.cache
    def review_composer(cls) -> ReviewComposer:
        return ReviewComposer()
