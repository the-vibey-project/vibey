# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from vibey.infrastructure.gh.services.interfaces.case_result_interface import CaseResultInterface


@dataclass(frozen=True)
class CaseResult(CaseResultInterface):
    """What one review of one case came to, and the evidence for it.

    `blocked` is whether the gate would have stopped the change -- any verdict but an
    explicit pass. For a defect, `located` says some finding was about the planted lines and
    `classed` that such a finding also named the defect's class. `code` is the review's
    outcome code (`vibey.infrastructure.gh.services.review_outcome`), `reviewed` whenever there was a verdict.
    """

    case_id: str
    kind: str
    outcome: str
    code: str
    defect_class: str = ""
    seconds: float = 0.0
    attempts: int = 0
    parts: int = 0
    blocked: bool = False
    located: bool = False
    classed: bool = False
    findings: int = 0
    blocking_findings: int = 0
    matched: str = ""
    reason: str = ""
    evidence: tuple[Mapping[str, Any], ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "case": self.case_id,
            "kind": self.kind,
            "class": self.defect_class,
            "outcome": self.outcome,
            "code": self.code,
            "seconds": round(self.seconds, 1),
            "attempts": self.attempts,
            "parts": self.parts,
            "blocked": self.blocked,
            "located": self.located,
            "classed": self.classed,
            "findings": self.findings,
            "blocking_findings": self.blocking_findings,
            "matched": self.matched,
            "reason": self.reason,
            "evidence": [dict(item) for item in self.evidence],
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> CaseResult:
        return cls(
            case_id=str(value["case"]),
            kind=str(value["kind"]),
            outcome=str(value["outcome"]),
            code=str(value["code"]),
            defect_class=str(value.get("class", "")),
            seconds=float(value.get("seconds", 0.0)),
            attempts=int(value.get("attempts", 0)),
            parts=int(value.get("parts", 0)),
            blocked=bool(value.get("blocked", False)),
            located=bool(value.get("located", False)),
            classed=bool(value.get("classed", False)),
            findings=int(value.get("findings", 0)),
            blocking_findings=int(value.get("blocking_findings", 0)),
            matched=str(value.get("matched", "")),
            reason=str(value.get("reason", "")),
            evidence=tuple(dict(item) for item in value.get("evidence") or ()),
        )
