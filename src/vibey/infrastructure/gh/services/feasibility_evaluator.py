# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from vibey.infrastructure.gh.models.pipeline_verdict import PipelineVerdict
from vibey.infrastructure.gh.models.stage_verdict import StageVerdict
from vibey.infrastructure.gh.services.feasibility import Feasibility
from vibey.infrastructure.gh.services.gap import Gap
from vibey.infrastructure.gh.services.interfaces.feasibility_evaluator_interface import (
    FeasibilityEvaluatorInterface,
)
from vibey.infrastructure.gh.services.stage import Stage
from vibey.infrastructure.gh.services.state_vector import StateVector


class FeasibilityEvaluator(FeasibilityEvaluatorInterface):
    """`x ⪰ r` at every stage of a path, three-valued, shortfalls in priority order.

    `report_first` names the materials whose gaps lead the report, in that order; every
    other gap follows in pipeline order, then in the paper's material and property order.
    """

    def __init__(self, *, report_first: Sequence[str] = Feasibility.DEFAULT_REPORT_FIRST) -> None:
        unknown = [m for m in report_first if m not in Feasibility.MATERIALS]
        if unknown:
            raise ValueError(
                f"report_first names no such material: {unknown}; see {Feasibility.MATERIALS}"
            )
        self._first = tuple(report_first)

    def evaluate(self, state: StateVector, stages: Sequence[Stage]) -> PipelineVerdict:
        judged: list[StageVerdict] = []
        order = {stage.name: index for index, stage in enumerate(stages)}
        # Distinct coordinates, not requirement instances: agency needed at five stages is
        # one unknown to measure, not five, and confidence should say so.
        required: set[str] = set()
        measured: set[str] = set()
        for stage in stages:
            gaps: list[Gap] = []
            for need in stage.requirements:
                reading = state.get(need.material, need.prop)
                required.add(reading.name)
                if reading.known:
                    measured.add(reading.name)
                if reading.value is not None and reading.value >= need.minimum:
                    continue
                gaps.append(
                    Gap(
                        stage=stage.name,
                        material=need.material,
                        prop=need.prop,
                        minimum=need.minimum,
                        value=reading.value,
                        source=reading.source,
                    )
                )
            judged.append(
                StageVerdict(stage.name, self._combine(g.verdict for g in gaps), tuple(gaps))
            )
        gaps = [gap for verdict in judged for gap in verdict.gaps]
        ranked = sorted(gaps, key=lambda gap: self._rank(gap, order))
        blocked = next((v.stage for v in judged if v.verdict == Feasibility.NO), None)
        return PipelineVerdict(
            verdict=self._combine(v.verdict for v in judged),
            stages=tuple(judged),
            blocked_at=blocked,
            shortfalls=tuple(g for g in ranked if g.verdict == Feasibility.NO),
            unknowns=tuple(g for g in ranked if g.verdict == Feasibility.UNKNOWN),
            required=len(required),
            required_measured=len(measured),
        )

    @staticmethod
    def _combine(verdicts: Iterable[str]) -> str:
        """Kleene's AND: one `no` decides it, any `unknown` withholds a `yes`."""
        seen = set(verdicts)
        if Feasibility.NO in seen:
            return Feasibility.NO
        return Feasibility.UNKNOWN if Feasibility.UNKNOWN in seen else Feasibility.YES

    def _rank(self, gap: Gap, order: Mapping[str, int]) -> tuple[int, int, int, int]:
        lead = self._first.index(gap.material) if gap.material in self._first else len(self._first)
        return (
            lead,
            order[gap.stage],
            Feasibility.MATERIALS.index(gap.material),
            Feasibility.PROPERTIES.index(gap.prop),
        )
