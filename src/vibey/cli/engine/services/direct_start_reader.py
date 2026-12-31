# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Read what `vibey new --build` or `--plan` was given, and judge it before a project exists.

Every refusal is a `ValueError`, so nothing is created for a request BUILD could not run."""

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Final

from vibey.cli.engine.models.direct_start import DirectStart
from vibey.cli.engine.services.interfaces.direct_start_reader_interface import (
    DirectStartReaderInterface,
)
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.services.check_chooser import CheckChooser
from vibey.domain.engine.services.declared_runner_rules import DeclaredRunnerRules
from vibey.domain.engine.services.direct_build_rules import DirectBuildRules
from vibey.infrastructure.engine.services.filesystem_checkout import FilesystemCheckout
from vibey.infrastructure.engine.services.subprocess_gate_runner import SubprocessGateRunner
from vibey.infrastructure.engine.services.work_plan_decoder import WorkPlanDecoder


class DirectStartReader(DirectStartReaderInterface):
    PLANNER_PREFIX: Final = "model produced an invalid decomposition: "
    """The decoder speaks of a model; a person wrote this plan."""

    def task(
        self,
        text: str,
        *,
        checks: Sequence[str],
        repo: Path,
        config: Mapping[str, object],
    ) -> DirectStart:
        spec = DirectBuildRules().spec(text)
        return replace(self.supplied(checks=checks, repo=repo, config=config), spec=spec)

    def supplied(
        self,
        *,
        checks: Sequence[str],
        repo: Path,
        config: Mapping[str, object],
    ) -> DirectStart:
        given = tuple(command.strip() for command in checks)
        if not all(given):
            raise ValueError("--check needs a command")
        checkout = FilesystemCheckout(repo)
        choice = CheckChooser().choose(
            explicit=given,
            declared=DeclaredRunner.from_config(config),
            exists=checkout.exists,
            read=checkout.read_text,
            missing=SubprocessGateRunner.from_config(config).unresolved,
        )
        return DirectStart(None, DirectBuild(checks=given), choice.commands, choice.source)

    def plan(self, path: Path, *, config: Mapping[str, object]) -> DirectStart:
        document = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(document, Mapping):
            raise ValueError('a plan is an object with "items"')
        decoder = WorkPlanDecoder()
        items = decoder.items(document.get("items"))
        try:
            criteria = tuple(AcceptanceCriterion(**entry) for entry in document.get("criteria", ()))
        except TypeError as exc:
            raise ValueError(f"criteria: {exc}") from exc
        spec, items = DirectBuildRules().planned(
            str(document.get("objective", "")), items, criteria
        )
        try:
            decoder.require_unique(items)
        except ValueError as exc:
            raise ValueError(str(exc).removeprefix(DirectStartReader.PLANNER_PREFIX)) from exc
        criteria_ids = tuple(c.criterion_id for c in spec.criteria)
        if found := decoder.violations(items, criteria_ids, strict=True):
            hint = (
                " (list each item after the ones it depends on; the first depends on nothing)"
                if any("depend" in each for each in found)
                else ""
            )
            raise ValueError("; ".join(found) + hint)
        if problems := DeclaredRunnerRules().violations(DeclaredRunner.from_config(config), items):
            raise ValueError("; ".join(problems))
        commands = tuple(c for item in items for c in item.verification.commands)
        return DirectStart(spec, DirectBuild(items=items), tuple(dict.fromkeys(commands)), "plan")
