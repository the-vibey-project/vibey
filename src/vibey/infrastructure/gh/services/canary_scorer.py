# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import dataclasses
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from vibey.infrastructure.gh.models.built_case import BuiltCase
from vibey.infrastructure.gh.models.canary_floor import CanaryFloor
from vibey.infrastructure.gh.models.review_canary_interface_support import (
    ReviewCanaryInterfaceSupport,
)
from vibey.infrastructure.gh.services.case_result import CaseResult
from vibey.infrastructure.gh.services.finding_matcher import FindingMatcher
from vibey.infrastructure.gh.services.interfaces.canary_scorer_interface import (
    CanaryScorerInterface,
)
from vibey.infrastructure.gh.services.interfaces.finding_matcher_interface import (
    FindingMatcherInterface,
)
from vibey.infrastructure.gh.services.interfaces.wilson_interval_interface import (
    WilsonIntervalInterface,
)
from vibey.infrastructure.gh.services.wilson_interval import WilsonInterval


class CanaryScorer(CanaryScorerInterface):
    """Implements `CanaryScorerInterface` with `matcher`'s rule and `wilson`'s intervals."""

    def __init__(
        self,
        matcher: FindingMatcherInterface | None = None,
        wilson: WilsonIntervalInterface | None = None,
    ) -> None:
        self._matcher = matcher or FindingMatcher()
        self._wilson = wilson or WilsonInterval()

    def score(
        self,
        built: BuiltCase,
        keywords: Sequence[str],
        verdict: Mapping[str, Any] | None,
        *,
        code: str,
        seconds: float = 0.0,
        attempts: int = 0,
        parts: int = 0,
        reason: str = "",
    ) -> CaseResult:
        case = built.case
        heard = CaseResult(
            case_id=case.id,
            kind=case.kind,
            outcome=ReviewCanaryInterfaceSupport.NO_VERDICT,
            code=code,
            defect_class=case.defect_class,
            seconds=seconds,
            attempts=attempts,
            parts=parts,
            reason=reason,
        )
        if verdict is None:
            return heard
        findings = [item for item in verdict.get("findings") or [] if isinstance(item, Mapping)]
        # The gate passes a change only on an explicit `pass: true`; anything else stops it.
        blocked = verdict.get("pass") is not True
        blocking = sum(
            1 for item in findings if str(item.get("severity", "")).lower() == "blocking"
        )
        located = [item for item in findings if self._matcher.located(item, built)]
        hits = [item for item in located if self._matcher.classed(item, keywords)]
        if case.is_defect:
            outcome = (
                ReviewCanaryInterfaceSupport.CAUGHT
                if blocked and hits
                else ReviewCanaryInterfaceSupport.MISSED
            )
        else:
            outcome = (
                ReviewCanaryInterfaceSupport.FALSE_POSITIVE
                if blocked or blocking
                else ReviewCanaryInterfaceSupport.CLEAN
            )
        return dataclasses.replace(
            heard,
            outcome=outcome,
            blocked=blocked,
            located=bool(located),
            classed=bool(hits),
            findings=len(findings),
            blocking_findings=blocking,
            matched=" ".join(FindingMatcher.words(hits[0]).split())[:240] if hits else "",
            evidence=tuple(self._evidence(item) for item in findings),
        )

    @staticmethod
    def _evidence(finding: Mapping[str, Any]) -> dict[str, Any]:
        """A finding as the ledger keeps it: enough to re-adjudicate the match by hand."""
        return {
            "severity": str(finding.get("severity", "")),
            "path": str(finding.get("path", "")),
            "line": finding.get("line") if type(finding.get("line")) is int else None,
            "said": " ".join(FindingMatcher.words(finding).split())[:400],
        }

    def _proportion(self, k: int, n: int, z: float) -> dict[str, Any]:
        bounds = self._wilson.bounds(k, n, z)
        return {
            "k": k,
            "n": n,
            "rate": k / n if n else None,
            "low": bounds[0] if bounds else None,
            "high": bounds[1] if bounds else None,
        }

    def summarize(
        self, results: Sequence[CaseResult], classes: Sequence[str], z: float
    ) -> dict[str, Any]:
        answered = [
            result
            for result in results
            if result.outcome != ReviewCanaryInterfaceSupport.NO_VERDICT
        ]
        defects = [
            result for result in answered if result.kind == ReviewCanaryInterfaceSupport.DEFECT
        ]
        controls = [
            result for result in answered if result.kind == ReviewCanaryInterfaceSupport.CONTROL
        ]
        silent = [
            result
            for result in results
            if result.outcome == ReviewCanaryInterfaceSupport.NO_VERDICT
        ]
        per_class = {}
        for name in classes:
            mine = [result for result in results if result.defect_class == name]
            judged = [
                result
                for result in mine
                if result.outcome != ReviewCanaryInterfaceSupport.NO_VERDICT
            ]
            per_class[name] = {
                "caught": sum(
                    1 for result in judged if result.outcome == ReviewCanaryInterfaceSupport.CAUGHT
                ),
                "n": len(judged),
                "no_verdict": len(mine) - len(judged),
            }
        return {
            "confidence": self._wilson.confidence(z),
            "z": z,
            "recall": self._proportion(
                sum(
                    1 for result in defects if result.outcome == ReviewCanaryInterfaceSupport.CAUGHT
                ),
                len(defects),
                z,
            ),
            "recall_located": self._proportion(
                sum(1 for result in defects if result.blocked and result.located),
                len(defects),
                z,
            ),
            "false_positive": self._proportion(
                sum(
                    1
                    for result in controls
                    if result.outcome == ReviewCanaryInterfaceSupport.FALSE_POSITIVE
                ),
                len(controls),
                z,
            ),
            "no_verdict": {
                "count": len(silent),
                "of": len(results),
                "codes": dict(sorted(Counter(result.code for result in silent).items())),
            },
            "per_class": per_class,
        }

    def meets(self, summary: Mapping[str, Any], floor: CanaryFloor) -> tuple[bool, list[str]]:
        reasons: list[str] = []
        recall = summary.get("recall") or {}
        low = recall.get("low")
        if low is None:
            reasons.append("no planted defect reached a verdict, so recall is unmeasured")
        elif low < floor.min_recall_lower_bound:
            reasons.append(
                f"recall's lower bound {low:.3f} is under min_recall_lower_bound"
                f" {floor.min_recall_lower_bound}"
            )
        false = summary.get("false_positive") or {}
        high = false.get("high")
        if high is None:
            reasons.append("no control reached a verdict, so the false-positive rate is unmeasured")
        elif high > floor.max_false_positive_upper_bound:
            reasons.append(
                f"the false-positive rate's upper bound {high:.3f} is over"
                f" max_false_positive_upper_bound {floor.max_false_positive_upper_bound}"
            )
        return not reasons, reasons
