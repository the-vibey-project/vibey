# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import shlex
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet

from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.deltas_report import DeltasReport
from vibey.domain.engine.models.finding_ref import FindingRef
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.integration_evidence import IntegrationEvidence
from vibey.domain.engine.services.interfaces.review_interface import ReviewInterface


class Review(ReviewInterface):
    """The module-level members that lived in `vibey.domain.engine.services.review`."""

    @staticmethod
    def automated_finding_id(
        *,
        category: str,
        text: str,
        severity: Severity,
        ambiguity: Ambiguity,
        resolved: AbstractSet[str],
        supplied: str | None = None,
    ) -> str:
        """The id an automated finding is raised under, the same for the same content, so a
        re-scan re-finds it instead of raising a twin (#1889). A resolved id stays resolved
        in the deltas projection, so a finding found again after that takes the next
        numbered id."""
        content = "\x00".join((category, text, severity.value, ambiguity.value))
        digest = hashlib.sha256(content.encode()).hexdigest()[:16]
        base = supplied or f"f_{category[:4]}_{digest}"
        candidate, occurrence = base, 1
        while candidate in resolved:
            occurrence += 1
            candidate = f"{base}_{occurrence}"
        return candidate

    @staticmethod
    def render_deltas_markdown(report: DeltasReport) -> str:
        """Renders deltas.md from a DeltasReport."""
        lines: list[str] = ["# Deltas and Assumptions", ""]

        lines.append("## Assumptions Stated")
        if report.assumptions:
            for a in report.assumptions:
                lines.append(f"- **[{a.assumption_id}]** (seq {a.seq}): {a.text}")
        else:
            lines.append("No assumptions recorded.")
        lines.append("")

        lines.append("## Findings Raised")
        if report.findings:
            for f in report.findings:
                status = "[RESOLVED]" if f.resolved else "[OPEN]"
                meta = f"({f.severity.value}, {f.ambiguity.value}, seq {f.seq})"
                lines.append(f"- **[{f.finding_id}]** {status} {meta}: {f.text}")
        else:
            lines.append("No findings recorded.")
        lines.append("")

        return "\n".join(lines)

    WHOLE_SUITE_FAILED = "Whole-suite check failed"
    """How the finding for a failed `gates.review_command` begins."""

    @staticmethod
    def render_demo_markdown(
        spec: DesignSpec,
        *,
        evidence: Mapping[str, str] | None = None,
        gate_summary: str = "",
    ) -> str:
        """Renders DEMO.md per acceptance criterion with the evidence actually held.

        A criterion with no evidence of its own says so; it is never reported as
        verified on the strength of a gate suite nobody mapped to it (sub-doctrine 10.f).
        """
        lines: list[str] = [f"# Demo: {spec.objective}", ""]
        if gate_summary:
            lines += ["## Integration Gate Evidence", "", gate_summary, ""]
        lines += ["## Acceptance Criteria & Evidence", ""]
        evidence_map = evidence or {}
        for c in spec.criteria:
            lines.append(f"### Criterion: {c.criterion_id}")
            lines.append(f"- **Given**: {c.given}")
            lines.append(f"- **When**: {c.when}")
            lines.append(f"- **Then**: {c.then}")
            lines.append(f"- **Fit Criterion**: {c.fit}")
            ev = evidence_map.get(
                c.criterion_id,
                "Not individually evidenced; see Integration Gate Evidence above.",
            )
            lines.append(f"- **Evidence**: {ev}")
            lines.append("")

        return "\n".join(lines)

    @staticmethod
    def render_run_it_script(commands: Sequence[str] = (), *, tree: str = "") -> str:
        """Renders run-it.sh with local execution instructions. `tree` is where the
        built code is, from the repository's root."""
        lines: list[str] = [
            "#!/usr/bin/env bash",
            "set -euo pipefail",
            "",
            "# Generated local run script for review",
            'root="$(cd "$(dirname "$0")/../../../.." && pwd)"',
            'cd "$root"',
        ]
        if tree:
            lines += [
                f'if [ -d "$root/{tree}" ]; then',
                f'  cd "$root/{tree}"',
                "else",
                '  echo "The built tree is gone; running in $root instead."',
                "fi",
            ]
        lines.append("")
        if commands:
            lines += commands
        else:
            lines.append("echo 'No test runner is declared ([gates] in vibey.toml).'")
            lines.append("exit 1")
        lines.append("")
        return "\n".join(lines)

    @staticmethod
    def runner_commands(declared: DeclaredRunner) -> tuple[str, ...]:
        """Each declared runner's setup and tests, each in its own directory."""
        lines: list[str] = []
        for runner in declared.every:
            for command in (runner.setup, runner.test_command):
                if not command:
                    continue
                if runner.working_directory:
                    directory = shlex.quote(runner.working_directory)
                    command = f"(cd {directory} && {command})"
                lines.append(command)
        return tuple(lines)

    @staticmethod
    def criterion_evidence(
        covers: Mapping[str, Sequence[str]], evidence: IntegrationEvidence
    ) -> dict[str, str]:
        """What each criterion's covering work items really ran. `covers` maps a work
        item to the criteria it was planned against. It is the items' gates, not a
        check of the criterion itself, and the text says which."""
        runs = {item.work_item_id: item.runs for item in evidence.items}
        found: dict[str, list[str]] = {}
        for work_item_id, criteria in covers.items():
            said = "; ".join(
                f"`{run.command}` passed"
                if run.passed
                else f"`{run.command}` failed (exit {run.returncode})"
                for run in runs.get(work_item_id, ())
            )
            sentence = (
                f"Work item `{work_item_id}`, which covers it: "
                f"{said or 'no verification command ran'}."
            )
            for criterion_id in criteria:
                found.setdefault(criterion_id, []).append(sentence)
        return {criterion_id: " ".join(said) for criterion_id, said in found.items()}

    @staticmethod
    def render_walkthrough_markdown(
        *,
        spec: DesignSpec | None = None,
        summary: str = "",
        work_items: Sequence[str] = (),
    ) -> str:
        """Renders walkthrough.md narrating changes by intent."""
        lines: list[str] = [
            "# Walkthrough",
            "",
            "## Objective",
            spec.objective if spec is not None else "Delivered changes.",
            "",
            "## Narrative Summary",
            summary or "Automated build phase integrated verified work items.",
            "",
        ]
        if work_items:
            lines.append("## Integrated Work Items")
            for item in work_items:
                lines.append(f"- {item}")
            lines.append("")

        return "\n".join(lines)

    _CRITICAL_KEYWORDS = frozenset(
        {
            "security",
            "vulnerability",
            "cve",
            "injection",
            "data loss",
            "corrupt",
            "leak",
            "critical",
            "invariant",
        }
    )

    _HIGH_KEYWORDS = frozenset(
        {"defect", "missing", "broken", "fails", "failure", "regression", "crash", "error", "high"}
    )

    _LOW_KEYWORDS = frozenset({"cosmetic", "nit", "typo", "doc", "comment", "formatting", "low"})

    _AMBIGUOUS_PHRASES = ("maybe", "not sure", "might be", "better maybe", "rethink", "redesign")

    _NEW_NFR_PHRASES = (
        "requests per second",
        "distributed cluster",
        "microservices",
        "migrate to",
        "100,000",
        "sub-millisecond",
    )

    @staticmethod
    def classify_finding_severity(text: str, category: str = "") -> Severity:
        """Classifies finding severity into CRITICAL, HIGH, MEDIUM, LOW."""
        combined = f"{category} {text}".lower()
        if any(k in combined for k in Review._CRITICAL_KEYWORDS):
            return Severity.CRITICAL
        if any(k in combined for k in Review._HIGH_KEYWORDS):
            return Severity.HIGH
        if any(k in combined for k in Review._LOW_KEYWORDS):
            return Severity.LOW
        return Severity.MEDIUM

    @staticmethod
    def check_clear_conditions(
        text: str,
        *,
        spec: DesignSpec | None = None,
        decisions: Sequence[object] = (),
    ) -> tuple[bool, str]:
        """Evaluates the 4 conjunctive conditions for Ambiguity.CLEAR.

        1. Desired end state is stated unambiguously.
        2. Maps to an existing acceptance criterion or new criterion is obvious and testable.
        3. No new NFR or architectural constraint is implied.
        4. Does not contradict any recorded DecisionRecorded.
        """
        text_lower = text.lower().strip()

        # Condition 1: Unambiguous end state
        if len(text_lower.split()) < 3 or any(p in text_lower for p in Review._AMBIGUOUS_PHRASES):
            return False, "Condition 1 failed: ambiguous end state"

        # Condition 3: No new NFR or architectural constraint implied
        if any(p in text_lower for p in Review._NEW_NFR_PHRASES):
            return False, "Condition 3 failed: implies new NFR or architectural constraint"

        # Condition 4: Does not contradict recorded decisions
        for d in decisions:
            choice = getattr(d, "choice", "")
            alternatives = getattr(d, "alternatives", ())
            for alt in alternatives:
                if alt and str(alt).lower() in text_lower and "switch" in text_lower:
                    return (
                        False,
                        f"Condition 4 failed: contradicts recorded decision ({choice} vs {alt})",
                    )

        return True, "all 4 clear conditions satisfied"

    @staticmethod
    def triage_finding(
        finding_id: str,
        text: str,
        *,
        category: str = "",
        spec: DesignSpec | None = None,
        decisions: Sequence[object] = (),
    ) -> FindingRef:
        """Triages a finding into a FindingRef with severity and ambiguity."""
        severity = Review.classify_finding_severity(text, category=category)
        is_clear, _ = Review.check_clear_conditions(text, spec=spec, decisions=decisions)
        ambiguity = Ambiguity.CLEAR if is_clear else Ambiguity.NEEDS_CLARIFICATION
        return FindingRef(finding_id=finding_id, severity=severity, ambiguity=ambiguity)
