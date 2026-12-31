# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Read what `vibey new --build` or `--plan` was given, and judge it before a project exists.

Every refusal is a `ValueError`, so nothing is created for a request BUILD could not run."""

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

from vibey.cli.engine.models.direct_start import DirectStart
from vibey.cli.engine.services.interfaces.direct_start_reader_interface import (
    DirectStartReaderInterface,
)
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.services.check_chooser import CheckChooser
from vibey.domain.engine.services.declared_runner_rules import DeclaredRunnerRules
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.direct_build_rules import DirectBuildRules
from vibey.infrastructure.engine.services.filesystem_checkout import FilesystemCheckout
from vibey.infrastructure.engine.services.subprocess_gate_runner import SubprocessGateRunner
from vibey.infrastructure.engine.services.work_plan_decoder import WorkPlanDecoder


class DirectStartReader(DirectStartReaderInterface):
    def task(
        self,
        text: str,
        *,
        checks: Sequence[str],
        repo: Path,
        config: Mapping[str, object],
    ) -> DirectStart:
        return self.supplied(DirectBuildRules().spec(text), checks=checks, repo=repo, config=config)

    def supplied(
        self,
        spec: DesignSpec,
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
        return DirectStart(spec, DirectBuild(checks=given), choice.commands, choice.source)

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
        decoder.require_unique(items)
        decoder.require_valid(items, tuple(c.criterion_id for c in spec.criteria), strict=True)
        if problems := DeclaredRunnerRules().violations(DeclaredRunner.from_config(config), items):
            raise ValueError("; ".join(problems))
        commands = tuple(c for item in items for c in item.verification.commands)
        return DirectStart(spec, DirectBuild(items=items), tuple(dict.fromkeys(commands)), "plan")
