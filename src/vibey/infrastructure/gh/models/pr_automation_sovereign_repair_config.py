# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class PrAutomationSovereignRepairConfig:
    """Whether a failing review is corrected by an open-weights model, and how (#1400).

    With `enabled`, a review whose findings make it fail is handed, findings and all, to
    gptossloop on a GitHub-hosted runner with a declared open-weights model. The patch it
    writes is published to the pull request's branch by the same guarded step the paid
    repair uses, CI and the exact-head review run again on the new head, and the bounded
    `max_repair_attempts` budget is spent one attempt per patch. A repair that produces no
    patch, or a budget that is spent, hands the pull request to a person by label.

    Off by default: a local model's finding can be wrong (the large-diff study measured
    11-56% false positives per part), so letting one start an edit is a decision the
    repository declares aloud. No paid counterparty is reached on this path (8.a).
    """

    enabled: bool = False
    # A GitHub-hosted runner label: the model runs on the runner's CPU, so a repair never
    # contends with live reviews for the self-hosted model slot.
    runs_on: str = "ubuntu-24.04-arm"
    # Ollama models, tried in order until one can be pulled.
    models: tuple[str, ...] = ("gpt-oss:20b",)
    max_turns: int = 30
    # The agent step's limit. A hosted job stops at 360 minutes; this leaves room to set
    # up and to hand the patch over.
    timeout_minutes: int = 150

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        if not isinstance(self.enabled, bool):
            raise ValueError(  # noqa: TRY004
                f"pr_automation.sovereign_repair.enabled must be true or false, not {self.enabled!r}"
            )
        if not isinstance(
            self.runs_on, str
        ) or not InfrastructureGhConfig._RUNNER_LABEL_RE.fullmatch(self.runs_on):
            raise ValueError(
                "pr_automation.sovereign_repair.runs_on must be one runner label of letters,"
                f" digits, '.', '_' or '-': {self.runs_on!r}"
            )
        if not self.models:
            raise ValueError("pr_automation.sovereign_repair.models must name at least one model")
        for model in self.models:
            if not isinstance(model, str) or not InfrastructureGhConfig._OLLAMA_MODEL_RE.fullmatch(
                model
            ):
                raise ValueError(
                    f"pr_automation.sovereign_repair.models entry is not an Ollama model: {model!r}"
                )
        if len(set(self.models)) != len(self.models):
            raise ValueError("pr_automation.sovereign_repair.models must not repeat a model")
        if type(self.max_turns) is not int or not 1 <= self.max_turns <= 200:
            raise ValueError(
                "pr_automation.sovereign_repair.max_turns must be a whole number from 1 to 200"
            )
        if type(self.timeout_minutes) is not int or not 10 <= self.timeout_minutes <= 330:
            raise ValueError(
                "pr_automation.sovereign_repair.timeout_minutes must be a whole number from 10 to 330"
            )

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> PrAutomationSovereignRepairConfig:
        """The configuration `[pr_automation.sovereign_repair]` declares, every key it leaves
        out at its default. A key this table does not know is refused, never ignored."""
        known = {field.name for field in dataclasses.fields(cls)}
        unknown = sorted(set(table) - known)
        if unknown:
            raise ValueError(f"pr_automation.sovereign_repair does not know {', '.join(unknown)}")
        values = dict(table)
        models = values.get("models")
        if isinstance(models, list):
            values["models"] = tuple(models)
        return cls(**values)  # type: ignore[arg-type]
