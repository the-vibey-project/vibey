# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`VIBEY_PG_MIGRATE_URL` -- the ledger OWNER's DSN (ADR-0055) -- never reaches a child.

It is the one credential that can rewrite the ledger once the roles are split, and it
sits in the worker's environment next to `VIBEY_PG_URL`. Every child vibey starts
builds its environment from an allow-list under a rule that forbids `VIBEY_*`; this
pins that for the migration DSN by name, for each kind of child, and pins that no
declaration can put it back.
"""

from pathlib import Path

import pytest

from vibey.infrastructure.engine.services.az_cli_subprocess_executor import AzCliSubprocessExecutor
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.clean_git_env_subprocess_executor import (
    CleanGitEnvSubprocessExecutor,
)
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.gh_cli_subprocess_executor import GhCliSubprocessExecutor
from vibey.infrastructure.engine.services.subprocess_gate_runner import SubprocessGateRunner
from vibey.infrastructure.engine.services.vibey_skills_context_compiler import (
    VibeySkillsContextCompiler,
)

_NAME = "VIBEY_PG_MIGRATE_URL"


@pytest.fixture(autouse=True)
def _worker_holds_the_owner_dsn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(_NAME, "postgresql://vibey_owner:secret@db/vibey")


@pytest.mark.parametrize(
    "engine", sorted(ClaudeloopLocalDescriptors.by_engine_id(), key=lambda e: e.value)
)
def test_no_engine_session_receives_it(engine: object) -> None:
    descriptor = ClaudeloopLocalDescriptors.by_engine_id()[engine]  # type: ignore[index]
    env = EngineEnvironmentPolicy().environment(descriptor).build()
    assert _NAME not in env


def test_no_gate_command_git_call_az_call_or_skills_cli_receives_it(
    tmp_path: Path,
) -> None:
    builders = {
        "gate": SubprocessGateRunner()._environment,
        "git": CleanGitEnvSubprocessExecutor()._environment,
        "az": AzCliSubprocessExecutor().environment,
        "gh": GhCliSubprocessExecutor().environment,
        "skills": VibeySkillsContextCompiler(
            mode="shadow", index_path=tmp_path / "index"
        )._environment,
    }
    leaked = {kind for kind, builder in builders.items() if _NAME in builder.build()}
    assert leaked == set()


@pytest.mark.parametrize(
    "declare",
    [
        lambda: EngineEnvironmentPolicy(allow=(_NAME,)),
        lambda: EngineEnvironmentPolicy.from_config(
            {"engine_environment": {"engines": {"claudeloop": [_NAME]}}}
        ),
        lambda: SubprocessGateRunner.from_config({"gates": {"env_allow": [_NAME]}}),
        lambda: AzCliSubprocessExecutor(env_allow=(_NAME,)),
        lambda: GhCliSubprocessExecutor(env_allow=(_NAME,)),
    ],
)
def test_no_declaration_can_put_it_back(declare: object) -> None:
    with pytest.raises(ValueError, match=_NAME):
        declare()  # type: ignore[operator]
