# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The environment a test run's child is given: exactly this, and nothing else (issue #453)."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from uuid import UUID

from vibey.domain.engine.services.interfaces.env_name_patterns_interface import (
    EnvNamePatternsInterface,
)
from vibey.infrastructure.engine.services.interfaces.harness_child_environment_interface import (
    HarnessChildEnvironmentInterface,
)


class HarnessChildEnvironment(HarnessChildEnvironmentInterface):
    """The instance's `base_env` names, the request's pass-through values, the run marker and a
    private `COVERAGE_FILE`. No `GIT_*` ever: a hook's `GIT_DIR` would re-point git inside the
    tests (ADR-0045 section 4)."""

    def __init__(self, base_env: EnvNamePatternsInterface) -> None:
        self._base_env = base_env

    def build(
        self,
        *,
        instance_environ: Mapping[str, str],
        request_env: Sequence[tuple[str, str]],
        run_id: UUID,
        coverage_file: Path,
    ) -> dict[str, str]:
        child = dict(self._base_env.select(instance_environ))
        child.update(request_env)
        child = {name: value for name, value in child.items() if not name.startswith("GIT_")}
        child["VIBEY_HARNESS_RUN"] = str(run_id)
        child["COVERAGE_FILE"] = str(coverage_file)
        return child
