# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The engine process launcher spawns and resolves through injected seams (#422)."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, TextIO

from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.engine_process_launcher import EngineProcessLauncher
from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter
from vibey.infrastructure.engine.services.orchestrator_python_env import OrchestratorPythonEnv


class _Spawner:
    def __init__(self) -> None:
        self.spawned: list[dict[str, Any]] = []

    async def spawn(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str],
        stdout: int | TextIO,
        stderr: int | TextIO,
        cwd: Path | None,
        start_new_session: bool,
    ) -> Any:
        self.spawned.append(
            {"argv": tuple(argv), "env": dict(env), "cwd": cwd, "group": start_new_session}
        )
        return "process"


class _Locator:
    def __init__(self, **paths: str) -> None:
        self._paths = paths

    def which(self, name: str) -> str | None:
        return self._paths.get(name)


def _launcher(spawner: _Spawner, locator: _Locator) -> EngineProcessLauncher:
    return EngineProcessLauncher(
        ClaudeloopLocalDescriptors.by_engine_id()[EngineId.CLAUDELOOP],
        environment=EngineEnvironmentPolicy(),
        env_overlay={"EXTRA": "engine"},
        python_env=OrchestratorPythonEnv(),
        spawner=spawner,
        locator=locator,
    )


async def test_a_spawn_carries_the_allow_listed_environment_and_the_session_overlay() -> None:
    spawner = _Spawner()

    process = await _launcher(spawner, _Locator()).spawn(
        "loop",
        "run",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=Path("work"),
        start_new_session=True,
        session={"ONLY": "run"},
    )

    assert process == "process"
    (call,) = spawner.spawned
    assert (call["argv"], call["cwd"], call["group"]) == (("loop", "run"), Path("work"), True)
    assert call["env"]["EXTRA"] == "engine" and call["env"]["ONLY"] == "run"


def test_a_binary_on_the_path_is_made_absolute_and_an_unknown_one_is_left() -> None:
    launcher = _launcher(_Spawner(), _Locator(loop="/opt/loop"))

    assert launcher.resolve(("loop", "run")) == ("/opt/loop", "run")
    assert launcher.resolve(("other", "run")) == ("other", "run")


def test_the_adapter_looks_its_binary_up_through_the_same_seam() -> None:
    adapter = LoopProcessAdapter(
        ClaudeloopLocalDescriptors.by_engine_id()[EngineId.CLAUDELOOP], locator=_Locator()
    )

    assert adapter.help_text is None
