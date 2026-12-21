# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from vibey.infrastructure.gh.services.interfaces.outcome_table_interface import (
    OutcomeTableInterface,
)
from vibey.infrastructure.gh.services.interfaces.outcome_vocabulary_interface import (
    OutcomeVocabularyInterface,
)
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome
from vibey.infrastructure.gh.services.run_record import RunRecord


@dataclass(frozen=True)
class OutcomeTable(OutcomeTableInterface):
    """The records of a stated span of runs, counted (`OutcomeTableInterface`, by shape)."""

    repository: str
    workflow: str
    limit: int
    read_at: str
    runs: tuple[RunRecord, ...]
    vocabulary: OutcomeVocabularyInterface = field(
        default_factory=lambda: ReviewOutcome.review_outcomes()
    )

    def _readable(self) -> list[Mapping[str, Any]]:
        return [
            run.record
            for run in self.runs
            if run.record is not None
            and run.source in (ReviewOutcome.SOURCE_GATE, ReviewOutcome.SOURCE_EVALUATE)
        ]

    def counts(self, key: str) -> dict[str, int]:
        tally = Counter(str(record.get(key, "")) for record in self._readable())
        return dict(sorted(tally.items(), key=lambda item: (-item[1], item[0])))

    def sources(self) -> dict[str, int]:
        tally = Counter(run.source for run in self.runs)
        return {source: tally.get(source, 0) for source in ReviewOutcome.SOURCES}

    def span(self) -> dict[str, Any]:
        if not self.runs:
            return {"runs": 0}
        oldest, newest = self.runs[-1], self.runs[0]
        return {
            "runs": len(self.runs),
            "oldest": {"run_id": oldest.run_id, "created_at": oldest.created_at},
            "newest": {"run_id": newest.run_id, "created_at": newest.created_at},
        }

    def as_json(self) -> dict[str, Any]:
        return {
            "repository": self.repository,
            "workflow": self.workflow,
            "asked_for": self.limit,
            "read_at": self.read_at,
            "span": self.span(),
            "sources": self.sources(),
            "lanes": self.counts("lane"),
            "codes": self.counts("code"),
            "verdicts": self.counts("verdict"),
            "runs": [run.as_json() for run in self.runs],
        }

    def render(self) -> str:
        span = self.span()
        lines = [
            (
                f"Review outcomes: {self.repository}, workflow {self.workflow},"
                f" the last {span['runs']} run(s) (asked for {self.limit}); read {self.read_at}"
            ),
        ]
        if not self.runs:
            lines.append("No runs of the workflow were found, so nothing is counted.")
            return "\n".join(lines) + "\n"
        oldest, newest = span["oldest"], span["newest"]
        lines.append(
            f"Span: run {oldest['run_id']} ({oldest['created_at']}) to run"
            f" {newest['run_id']} ({newest['created_at']})."
        )
        lines.append(
            "Records: "
            + ", ".join(f"{count} {source}" for source, count in self.sources().items())
            + ". Only gate and evaluate records are counted below; every other run is"
            " named at the end, never folded in."
        )
        for title, key, table in (
            ("Lane decision", "lane", self.vocabulary.lanes),
            ("Outcome code", "code", self.vocabulary.codes),
            ("Verdict", "verdict", None),
        ):
            lines.append("")
            lines.append(f"{title}:")
            counted = self.counts(key)
            if not counted:
                lines.append("  (no readable records)")
            width = max((len(name) for name in counted), default=0)
            for name, count in counted.items():
                meaning = ""
                if table is not None:
                    meaning = "  " + table.get(name, f"not in the vocabulary: {name!r}")
                lines.append(f"  {name.ljust(width)}  {count:>4}{meaning}")
        missing = [
            run
            for run in self.runs
            if run.source not in (ReviewOutcome.SOURCE_GATE, ReviewOutcome.SOURCE_EVALUATE)
        ]
        if missing:
            lines.append("")
            lines.append("Runs with no readable record:")
            for run in missing:
                why = f": {run.problem}" if run.problem else ""
                lines.append(
                    f"  run {run.run_id} ({run.created_at}, {run.conclusion}) {run.source}{why}"
                )
        return "\n".join(lines) + "\n"
