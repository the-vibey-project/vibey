# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence

from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
from vibey.infrastructure.gh.services.feasibility import Feasibility
from vibey.infrastructure.gh.services.interfaces.pipeline_interface import PipelineInterface
from vibey.infrastructure.gh.services.requirement import Requirement
from vibey.infrastructure.gh.services.stage import Stage


class Pipeline(PipelineInterface):
    """The ordered stages a run passes through. Nine by default; any order and any
    requirement vectors an adopter declares instead."""

    def __init__(self, stages: Sequence[Stage] | None = None) -> None:
        if stages is None:
            stages = Feasibility.default_stages()
        names = [stage.name for stage in stages]
        if not names or any(not name.strip() for name in names):
            raise ValueError("a pipeline needs at least one stage, and every stage a name")
        if len(set(names)) != len(names):
            raise ValueError(f"stage names must be unique: {names}")
        self._stages = tuple(stages)

    @classmethod
    def from_config(cls, config: EstimateConfig) -> Pipeline:
        """The pipeline `[estimate]` describes: its `stages` order (the defaults when
        empty), each stage's vector replaced by `[estimate.requirements.<stage>]` when that
        table exists. A stage with neither a default nor a table is refused by name, as is
        a table for a stage the pipeline never reaches -- silently ignoring either would
        let a typo change the verdict."""
        defaults = {stage.name: stage for stage in Feasibility.default_stages()}
        declared = {
            name: Stage(
                name,
                tuple(Requirement.parse(c, m) for c, m in needs),
                f"as declared in [estimate.requirements.{name}]",
            )
            for name, needs in config.requirements
        }
        order = config.stages or Feasibility.stage_names()
        stages: list[Stage] = []
        for name in order:
            if name in declared:
                stages.append(declared[name])
            elif name in defaults:
                stages.append(defaults[name])
            else:
                raise ValueError(
                    f"[estimate] stage {name!r} has no requirement vector: add"
                    f" [estimate.requirements.{name}] or use one of {Feasibility.stage_names()}"
                )
        stray = sorted(set(declared) - set(order))
        if stray:
            raise ValueError(
                f"[estimate.requirements] names stage(s) the pipeline never reaches: {stray}"
            )
        return cls(stages)

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(stage.name for stage in self._stages)

    def path(self, operation: str, start: str | None = None) -> tuple[Stage, ...]:
        names = self.names
        first = names[0] if start is None else start
        for name in (operation, first):
            if name not in names:
                raise ValueError(f"{name!r} is not a stage; the stages are {', '.join(names)}")
        begin, end = names.index(first), names.index(operation)
        if begin > end:
            raise ValueError(f"'{first}' comes after '{operation}' in the pipeline")
        return self._stages[begin : end + 1]
