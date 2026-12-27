# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What the integration gates actually did, as REVIEW's evidence (sub-doctrine 10.f).

`build.integrate` runs a work item's verification commands against the merged
integration branch. Each successful integrate writes what ran -- every command, its exit
code and the tail of its output -- to the ledger as an `ArtifactProduced` event of type
`integration_gate_results`. `review.demo` reads the cycle's latest record per work item
back and renders it as the evidence a person reviews.

Nothing here invents a result. Before this, `review.demo` was always enqueued with an
empty payload and fell back to a hard-coded "0 failures" test report and a
`{"coverage": 100, "status": "green"}` coverage file, so every REVIEW showed a green
report nobody had measured. Now:

- an item whose plan carried no verification commands is *unmeasured*, never green;
- a cycle with no record at all is unmeasured, and the report says so;
- coverage is never claimed, because vibey does not measure it.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from html import escape
from typing import TYPE_CHECKING

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.gate_run import GateRun
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.services.interfaces.integration_evidence_interface import (
    IntegrationEvidenceInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.models.item_evidence import ItemEvidence


@dataclass(frozen=True, slots=True)
class IntegrationEvidence(IntegrationEvidenceInterface):
    """A cycle's integration gate evidence: the latest record per work item."""

    GATE_RESULTS_ARTIFACT_TYPE = "integration_gate_results"

    """The `artifact_type` of the `ArtifactProduced` event a successful integrate records."""

    EVIDENCE_MISSING_GATE_KIND = "review_evidence_missing"

    """The human gate REVIEW parks on when it has no measured evidence to show."""

    _NO_EVIDENCE = "no integration gate evidence was recorded for this cycle"

    @staticmethod
    def quoteattr(value: str) -> str:
        """An XML attribute value, quoted. `html.escape` covers every character XML needs
        escaped (`&`, `<`, `>`, both quotes) without importing an XML library at all.

        Module-level because it is a pure two-line helper private to this module's
        renderer; a class would add nothing but ceremony (ADR-0016's last resort, stated).
        """
        return f'"{escape(value, quote=True)}"'

    items: tuple[ItemEvidence, ...]

    @classmethod
    def from_ledger(cls, events: Iterable[LedgerEvent], *, cycle: int) -> IntegrationEvidence:
        """Read this cycle's records in ledger order. A later record for an item
        supersedes an earlier one -- a repaired item's re-integration is what counts."""
        from vibey.domain.engine.models.item_evidence import ItemEvidence

        latest: dict[str, ItemEvidence] = {}
        for event in events:
            if (
                not event.interpretable
                or event.kind is not EventKind.ARTIFACT_PRODUCED
                or event.cycle != cycle
                or event.payload.get("artifact_type")
                != IntegrationEvidence.GATE_RESULTS_ARTIFACT_TYPE
            ):
                continue
            item = ItemEvidence.from_payload(event.payload)
            if item is not None:
                latest[item.work_item_id] = item
        return cls(items=tuple(latest.values()))

    @property
    def unmeasured(self) -> tuple[str, ...]:
        """The work items whose integration ran no verification command."""
        return tuple(item.work_item_id for item in self.items if not item.measured)

    @property
    def measured(self) -> bool:
        """True only when there is a record and every item ran at least one gate."""
        return bool(self.items) and not self.unmeasured

    def _runs(self) -> tuple[GateRun, ...]:
        return tuple(run for item in self.items for run in item.runs)

    def statement(self) -> str:
        """One plain sentence for the reviewer and for a gate prompt."""
        if not self.items:
            return f"Unmeasured: {IntegrationEvidence._NO_EVIDENCE}."
        runs = self._runs()
        failed = sum(1 for run in runs if not run.passed)
        sentence = (
            f"{len(runs)} integration gate run(s) across {len(self.items)} work item(s); "
            f"{failed} failed."
        )
        if self.unmeasured:
            sentence += (
                " Unmeasured -- no verification commands ran for: "
                + ", ".join(self.unmeasured)
                + "."
            )
        return sentence

    def junit_xml(self) -> str:
        """A JUnit report of exactly what ran. An unmeasured item is a skipped case,
        so it is visible in any JUnit viewer instead of silently absent."""
        runs = self._runs()
        failures = sum(1 for run in runs if not run.passed)
        skipped = len(self.unmeasured)
        cases: list[str] = []
        for item in self.items:
            classname = IntegrationEvidence.quoteattr(item.work_item_id)
            if not item.runs:
                cases.append(
                    f"    <testcase classname={classname} name="
                    f'"no verification commands"><skipped message="unmeasured"/></testcase>'
                )
            for run in item.runs:
                name = IntegrationEvidence.quoteattr(run.command)
                if run.passed:
                    cases.append(f"    <testcase classname={classname} name={name}/>")
                else:
                    cases.append(
                        f"    <testcase classname={classname} name={name}>"
                        f'<failure message="exit {run.returncode}">{escape(run.output_tail, quote=False)}'
                        "</failure></testcase>"
                    )
        if not cases:
            cases.append(f"    <!-- {IntegrationEvidence._NO_EVIDENCE} -->")
        counts = f'tests="{len(runs)}" failures="{failures}" skipped="{skipped}"'
        return "\n".join(
            (
                '<?xml version="1.0" encoding="UTF-8"?>',
                f"<testsuites {counts}>",
                f'  <testsuite name="integration-gates" {counts}>',
                *cases,
                "  </testsuite>",
                "</testsuites>",
                "",
            )
        )

    def coverage_json(self) -> str:
        """Coverage is not measured by vibey, so it is never claimed."""
        return json.dumps(
            {
                "measured": False,
                "reason": (
                    "vibey does not measure coverage; the gates that ran are in test-report.xml"
                ),
            },
            indent=2,
        )
