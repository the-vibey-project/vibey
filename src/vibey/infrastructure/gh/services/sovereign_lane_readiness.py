# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.gh.models.lane_state import LaneState
from vibey.infrastructure.gh.models.pr_automation_fallback_config import PrAutomationFallbackConfig
from vibey.infrastructure.gh.services.interfaces.lane_readiness_interface import (
    LaneReadinessInterface,
)
from vibey.infrastructure.gh.services.interfaces.model_sampler_interface import (
    ModelSamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.sovereign_lane_readiness_interface import (
    SovereignLaneReadinessInterface,
)
from vibey.infrastructure.gh.services.interfaces.sovereign_runner_interface import (
    SovereignRunnerInterface,
)


class SovereignLaneReadiness(SovereignLaneReadinessInterface, LaneReadinessInterface):
    """The runner and the model, each read from the thing that knows."""

    def __init__(
        self,
        fallback: PrAutomationFallbackConfig,
        *,
        runner: SovereignRunnerInterface,
        model: ModelSamplerInterface,
    ) -> None:
        self._fallback = fallback
        self._runner = runner
        self._model = model

    def assess(self) -> LaneState:
        problems: list[str] = []
        observed: list[str] = []
        self._assess_runner(problems, observed)
        name, url = self._fallback.model, self._fallback.base_url
        if self._model.sample(name) is None:
            problems.append(
                f"the model endpoint at {url} did not answer with {name}"
                " (unreachable, or the model is not held)"
            )
        else:
            observed.append(f"{name} answers at {url}")
        if problems:
            return LaneState(False, "; ".join(problems))
        return LaneState(True, "; ".join(observed))

    def _assess_runner(self, problems: list[str], observed: list[str]) -> None:
        plan, problem = self._runner.render()
        if plan is None:
            problems.append(problem)
            return
        runners, problem = self._runner.registered_runners(plan)
        if problem:
            problems.append(problem)
            return
        label, repository = self._fallback.runner_label, plan.repository
        labelled = [runner for runner in runners if label in runner.labels]
        online = [runner for runner in labelled if runner.online]
        if not online:
            held = f"{len(labelled)} registered, none online" if labelled else "none registered"
            problems.append(f"no runner labelled {label} is online for {repository} ({held})")
            return
        busy = sum(1 for runner in online if runner.busy)
        observed.append(
            f"runners online with label {label} for {repository}: {len(online)} ({busy} busy)"
        )
