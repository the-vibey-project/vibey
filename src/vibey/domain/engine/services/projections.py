# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence

from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.assumption_delta import AssumptionDelta
from vibey.domain.engine.models.cost_report_entry import CostReportEntry
from vibey.domain.engine.models.decision_log_entry import DecisionLogEntry
from vibey.domain.engine.models.deltas_report import DeltasReport
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.finding_delta import FindingDelta
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.open_items_view import OpenItemsView
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.models.work_ledger_entry import WorkLedgerEntry
from vibey.domain.engine.services.engine import StoredEngineId
from vibey.domain.engine.services.interfaces.projections_interface import ProjectionsInterface
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.phase_support import StoredPhase


class Projections(ProjectionsInterface):
    """Pure projections over a replayed event range (architecture-and-roadmap.md
    §4): OpenItems, DecisionLog, CostReport, Deltas, and Q&A. Projections are derived and
    disposable -- any of them can be rebuilt by replaying the log, which is
    exactly what makes them safe to materialize for query speed without ever
    becoming a second source of truth."""

    @staticmethod
    def build_open_items(events: Sequence[LedgerEvent]) -> OpenItemsView:
        return OpenItemsView(
            questions=Ledger.open_items(events, EventKind.QUESTION_ASKED),
            decisions=Ledger.open_items(events, EventKind.DECISION_RECORDED),
            assumptions=Ledger.open_items(events, EventKind.ASSUMPTION_STATED),
            findings=Ledger.open_items(events, EventKind.FINDING_RAISED),
        )

    @staticmethod
    def build_decision_log(events: Sequence[LedgerEvent]) -> tuple[DecisionLogEntry, ...]:
        superseded_by: dict[str, str] = {}
        entries: dict[str, DecisionLogEntry] = {}

        for event in sorted(events, key=lambda e: e.seq):
            if not event.interpretable or event.kind is not EventKind.DECISION_RECORDED:
                continue
            decision_id = str(event.payload["decision_id"])
            supersedes = event.payload.get("supersedes")
            if supersedes is not None:
                superseded_by[str(supersedes)] = decision_id
            entries[decision_id] = DecisionLogEntry(
                decision_id=decision_id,
                title=str(event.payload.get("title", "")),
                choice=str(event.payload.get("choice", "")),
                rationale=str(event.payload.get("rationale", "")),
                alternatives=Projections._as_str_tuple(event.payload.get("alternatives", [])),
                superseded_by=None,
                seq=event.seq,
            )

        return tuple(
            DecisionLogEntry(
                decision_id=e.decision_id,
                title=e.title,
                choice=e.choice,
                rationale=e.rationale,
                alternatives=e.alternatives,
                superseded_by=superseded_by.get(e.decision_id),
                seq=e.seq,
            )
            for e in sorted(entries.values(), key=lambda e: e.seq)
        )

    @staticmethod
    def build_cost_report(events: Sequence[LedgerEvent]) -> tuple[CostReportEntry, ...]:
        totals: dict[tuple[StoredPhase, StoredEngineId | None], list[float]] = {}

        for event in events:
            if event.kind is not EventKind.BUDGET_SPENT:
                continue
            key = (event.phase, event.engine_id)
            turns, dollars = totals.setdefault(key, [0, 0.0])
            turns_val = event.payload.get("turns", 0)
            dollars_val = event.payload.get("dollars", 0.0)
            totals[key][0] = turns + (turns_val if isinstance(turns_val, int | float) else 0)
            totals[key][1] = dollars + (
                dollars_val if isinstance(dollars_val, int | float) else 0.0
            )

        return tuple(
            CostReportEntry(phase=phase, engine_id=engine_id, turns=int(t), dollars=d)
            for (phase, engine_id), (t, d) in sorted(
                totals.items(), key=lambda kv: (kv[0][0].value, str(kv[0][1]))
            )
        )

    @staticmethod
    def build_work_ledger(events: Sequence[LedgerEvent]) -> tuple[WorkLedgerEntry, ...]:
        """Work threads by causing engine run, latest verdict per thread.

        Scope, stated because the key change narrowed it: this reports only
        verdicts that name a causing run. DESIGN and REVIEW verdicts never do --
        `infrastructure/db/design_ledger.py` and `review_ledger.py` both write
        `causation_id=None` unconditionally -- so every one of them is invisible
        here. Only BUILD verdicts, which carry the run that produced them, appear.

        That is a real narrowing and it is accepted deliberately, on a condition
        that can be checked rather than assumed: nothing in production reads this
        projection. `build_work_ledger` and `WorkLedgerEntry` are referenced by
        tests/domain/test_projections.py and by nothing else under src/vibey --
        no handler, no CLI command, no TUI view. So the events it omits are not
        omitted from anything a user or a worker sees.

        The condition is the thing to re-check, not the behaviour. The moment a
        caller appears, decide first whether it wants BUILD threads only. If it
        wants DESIGN and REVIEW too, the fix belongs in those two ledgers -- give
        their verdicts a real causing id -- and not here, because bucketing them
        under the string "None" would silently merge unrelated work into one row,
        which is the bug this replaced.
        """
        latest: dict[str, LedgerEvent] = {}
        for event in sorted(events, key=lambda e: e.seq):
            if not event.interpretable or event.kind is not EventKind.VERDICT_RENDERED:
                continue
            if event.causation_id is None:
                # See the docstring: DESIGN and REVIEW verdicts land here, and are
                # dropped rather than merged under a shared "None" bucket.
                continue
            latest[str(event.causation_id)] = event

        return tuple(
            WorkLedgerEntry(
                causation_id=cid,
                complete=bool(event.payload.get("complete", False)),
                remaining_work=Projections._as_str_tuple(event.payload.get("remaining_work", [])),
                last_seq=event.seq,
            )
            for cid, event in sorted(latest.items(), key=lambda kv: kv[1].seq)
        )

    @staticmethod
    def build_deltas(events: Sequence[LedgerEvent]) -> DeltasReport:
        """Builds a DeltasReport from ledger events.

        Assumptions and findings cannot be silently omitted from the review:
        every AssumptionStated and FindingRaised event recorded during the run
        is surfaced here.
        """
        assumptions_map: dict[str, AssumptionDelta] = {}
        findings_map: dict[str, FindingDelta] = {}
        resolved_findings: set[str] = set()

        for event in sorted(events, key=lambda e: e.seq):
            if not event.interpretable:
                continue
            if event.kind is EventKind.ASSUMPTION_STATED:
                aid = str(event.payload.get("assumption_id", ""))
                text = str(event.payload.get("text", ""))
                if aid:
                    assumptions_map[aid] = AssumptionDelta(
                        assumption_id=aid, text=text, seq=event.seq
                    )
            elif event.kind is EventKind.FINDING_RAISED:
                fid = str(event.payload.get("finding_id", ""))
                sev_str = str(event.payload.get("severity", "low")).lower()
                amb_str = str(event.payload.get("ambiguity", "needs_clarification")).lower()
                text = str(event.payload.get("text", ""))
                try:
                    severity = Severity(sev_str)
                except ValueError:
                    severity = Severity.LOW
                try:
                    ambiguity = Ambiguity(amb_str)
                except ValueError:
                    ambiguity = Ambiguity.NEEDS_CLARIFICATION
                if fid:
                    findings_map[fid] = FindingDelta(
                        finding_id=fid,
                        severity=severity,
                        ambiguity=ambiguity,
                        text=text,
                        seq=event.seq,
                        resolved=fid in resolved_findings,
                    )
            elif event.kind is EventKind.FINDING_RESOLVED:
                fid = str(event.payload.get("finding_id", ""))
                if fid:
                    resolved_findings.add(fid)
                    if fid in findings_map:
                        prior = findings_map[fid]
                        findings_map[fid] = FindingDelta(
                            finding_id=prior.finding_id,
                            severity=prior.severity,
                            ambiguity=prior.ambiguity,
                            text=prior.text,
                            seq=prior.seq,
                            resolved=True,
                        )

        return DeltasReport(
            assumptions=tuple(sorted(assumptions_map.values(), key=lambda a: a.seq)),
            findings=tuple(sorted(findings_map.values(), key=lambda f: f.seq)),
        )

    _STOPWORDS = frozenset(
        {
            "why",
            "did",
            "you",
            "use",
            "the",
            "for",
            "what",
            "how",
            "and",
            "with",
            "from",
            "is",
            "a",
            "an",
        }
    )

    @staticmethod
    def answer_why_question(events: Sequence[LedgerEvent], question: str) -> str:
        """Answers developer questions about what was built by reading the ledger.

        Examines DecisionRecorded and AssumptionStated events so that answers explain
        the recorded rationale rather than inventing a new one from a fresh model call.
        """
        words = [
            w.strip("?,.!:;\"'")
            for w in question.lower().split()
            if w.strip("?,.!:;\"'") not in Projections._STOPWORDS and len(w.strip("?,.!:;\"'")) > 1
        ]

        decisions: list[dict[str, object]] = []
        assumptions: list[dict[str, object]] = []

        for e in events:
            if not e.interpretable:
                continue
            if e.kind is EventKind.DECISION_RECORDED:
                decisions.append(dict(e.payload))
            elif e.kind is EventKind.ASSUMPTION_STATED:
                assumptions.append(dict(e.payload))

        matched_decisions = []
        for d in decisions:
            alts = " ".join(Projections._as_str_tuple(d.get("alternatives", [])))
            combined = (
                f"{d.get('decision_id', '')} {d.get('title', '')} "
                f"{d.get('choice', '')} {d.get('rationale', '')} {alts}"
            ).lower()
            if any(w in combined for w in words):
                matched_decisions.append(d)

        matched_assumptions = []
        for a in assumptions:
            combined = f"{a.get('assumption_id', '')} {a.get('text', '')}".lower()
            if any(w in combined for w in words):
                matched_assumptions.append(a)

        target_decisions = matched_decisions if matched_decisions else decisions
        target_assumptions = matched_assumptions if matched_assumptions else assumptions

        if not target_decisions and not target_assumptions:
            return "No decisions or assumptions recorded in the ledger."

        lines: list[str] = ["Based on the ledger:"]
        for d in target_decisions:
            did = d.get("decision_id", "decision")
            title = d.get("title", "")
            choice = d.get("choice", "")
            rationale = d.get("rationale", "")
            lines.append(f"- Decision [{did}] '{title}': chose '{choice}' because {rationale}")
        for a in target_assumptions:
            aid = a.get("assumption_id", "assumption")
            text = a.get("text", "")
            lines.append(f"- Assumption [{aid}]: {text}")

        return "\n".join(lines)

    @staticmethod
    def _as_str_tuple(value: object) -> tuple[str, ...]:
        return tuple(str(v) for v in value) if isinstance(value, list) else ()
