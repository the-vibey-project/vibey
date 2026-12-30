# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Review` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.ambiguity import Ambiguity
    from vibey.domain.engine.models.deltas_report import DeltasReport
    from vibey.domain.engine.models.finding_ref import FindingRef
    from vibey.domain.engine.models.severity import Severity


@runtime_checkable
class ReviewInterface(Protocol):
    @staticmethod
    def render_deltas_markdown(report: DeltasReport) -> str:
        """Renders deltas.md from a DeltasReport."""
        ...

    @staticmethod
    def render_demo_markdown(
        spec: Any, *, evidence: Mapping[str, str] | None = ..., gate_summary: str = ...
    ) -> str:
        """Renders DEMO.md per acceptance criterion with the evidence actually held."""
        ...

    @staticmethod
    def render_run_it_script(commands: Sequence[str] = ..., *, tree: str = ...) -> str:
        """Renders run-it.sh with local execution instructions."""
        ...

    @staticmethod
    def runner_commands(declared: Any) -> tuple[str, ...]:
        """Each declared runner's setup and tests, each in its own directory."""
        ...

    @staticmethod
    def criterion_evidence(covers: Mapping[str, Sequence[str]], evidence: Any) -> dict[str, str]:
        """What each criterion's covering work items really ran."""
        ...

    @staticmethod
    def render_walkthrough_markdown(
        *, spec: Any = ..., summary: str = ..., work_items: Sequence[str] = ...
    ) -> str:
        """Renders walkthrough.md narrating changes by intent."""
        ...

    @staticmethod
    def automated_finding_id(
        *,
        category: str,
        text: str,
        severity: Severity,
        ambiguity: Ambiguity,
        resolved: AbstractSet[str],
        supplied: str | None = ...,
    ) -> str:
        """The content-keyed id of an automated finding, skipping ids already resolved."""
        ...

    @staticmethod
    def classify_finding_severity(text: str, category: str = ...) -> Severity:
        """Classifies finding severity into CRITICAL, HIGH, MEDIUM, LOW."""
        ...

    @staticmethod
    def check_clear_conditions(
        text: str, *, spec: Any = ..., decisions: Sequence[object] = ...
    ) -> tuple[bool, str]:
        """Evaluates the 4 conjunctive conditions for Ambiguity.CLEAR."""
        ...

    @staticmethod
    def triage_finding(
        finding_id: str,
        text: str,
        *,
        category: str = ...,
        spec: Any = ...,
        decisions: Sequence[object] = ...,
    ) -> FindingRef:
        """Triages a finding into a FindingRef with severity and ambiguity."""
        ...
