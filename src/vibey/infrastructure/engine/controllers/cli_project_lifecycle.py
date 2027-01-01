# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio
import json
import tempfile
from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Final
from uuid import UUID

from vibey.domain.engine.models.lifecycle_conflict import LifecycleConflict
from vibey.domain.engine.models.lifecycle_failed import LifecycleFailed
from vibey.domain.engine.models.lifecycle_unavailable import LifecycleUnavailable
from vibey.infrastructure.engine.controllers.git_project_folders import GitProjectFolders
from vibey.infrastructure.engine.controllers.interfaces.cli_project_lifecycle_interface import (
    CliProjectLifecycleInterface,
)
from vibey.infrastructure.engine.controllers.lifecycle import Lifecycle
from vibey.infrastructure.engine.controllers.subprocess_vibey_runner import SubprocessVibeyRunner
from vibey.infrastructure.engine.services.interfaces.project_folders_interface import (
    ProjectFoldersInterface,
)
from vibey.infrastructure.engine.services.interfaces.vibey_command_runner_interface import (
    VibeyCommandRunnerInterface,
)


class CliProjectLifecycle(CliProjectLifecycleInterface):
    """Runs the audited commands for a device. `projects_root` is where it may make folders;
    with none declared, `create` says so (pausing, resuming and unwinding a project that exists
    need no folder)."""

    UNDECLARED: Final = (
        "this host has not allowed projects to be started from a device: set [hub] "
        "projects_root in vibey.toml on the host to a folder devices may create projects in"
    )

    def __init__(
        self,
        *,
        projects_root: Path | None,
        runner: VibeyCommandRunnerInterface | None = None,
        folders: ProjectFoldersInterface | None = None,
    ) -> None:
        self._root = projects_root
        self._runner = runner if runner is not None else SubprocessVibeyRunner()
        self._folders = folders if folders is not None else GitProjectFolders()

    async def create(
        self,
        name: str,
        intake: str,
        *,
        build: bool = False,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
        no_deploy: bool = False,
    ) -> Mapping[str, object]:
        if self._root is None:
            raise LifecycleUnavailable(self.UNDECLARED)
        folder = self._root / name
        try:
            await asyncio.to_thread(self._folders.make, folder)
        except FileExistsError as exc:
            raise LifecycleConflict(
                f"a folder named {name} already exists on the host; choose another name"
            ) from exc
        except OSError as exc:
            raise LifecycleFailed(f"the host could not make the folder: {exc}") from exc
        args = ["new", name, "--repo", str(folder), "--json"]
        if intake:
            args += ["--intake", intake]
        if build:
            args.append("--build")
        if no_deploy:
            args.append("--no-deploy")
        async with self._direct_args(checks, plan) as direct:
            created = await self._json("new", args + direct)
        project_id = created.get("project_id")
        if isinstance(project_id, str):
            # The interview is queued, and nothing runs it until a worker does.
            await self._must("retry", ["retry", project_id, "--keep-workers", "--start-worker"])
        return created

    async def skip_design(
        self,
        project_id: UUID,
        *,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
        by: str,
    ) -> Mapping[str, object]:
        async with self._direct_args(checks, plan) as direct:
            args = ["design", "skip", str(project_id), "--by", by, *direct]
            said = await self._must("design skip", args)
        await self._must("retry", ["retry", str(project_id), "--keep-workers", "--start-worker"])
        return {"message": said}

    async def start_work(self, project_id: UUID) -> Mapping[str, object]:
        out = await self._must(
            "retry", ["retry", str(project_id), "--keep-workers", "--start-worker"]
        )
        return {"message": out}

    async def pause_work(self, project_id: UUID) -> Mapping[str, object]:
        out = await self._must(
            "recover", ["recover", "--project", str(project_id), "--stop-workers"]
        )
        return {"message": out}

    async def abandon(
        self, project_id: UUID, reason: str, *, by: str, dry_run: bool
    ) -> Mapping[str, object]:
        args = ["abandon", str(project_id), "--reason", reason, "--by", by, "--json"]
        return await self._json("abandon", args + (["--dry-run"] if dry_run else []))

    @asynccontextmanager
    async def _direct_args(
        self, checks: Sequence[str], plan: Mapping[str, object] | None
    ) -> AsyncIterator[list[str]]:
        """`--check` per command, and a plan as the file `--plan` reads, removed afterwards."""
        args = [word for check in checks for word in ("--check", check)]
        if plan is None:
            yield args
            return
        with tempfile.TemporaryDirectory(prefix="vibey-plan-") as folder:
            path = Path(folder) / "plan.json"
            path.write_text(json.dumps(plan), encoding="utf-8")
            yield [*args, "--plan", str(path)]

    async def _must(self, command: str, args: Sequence[str]) -> str:
        result = await asyncio.to_thread(self._runner.run, args)
        if result.code != 0:
            raise Lifecycle.refusal(command, result)
        return result.stdout.strip()

    async def _json(self, command: str, args: Sequence[str]) -> dict[str, Any]:
        out = await self._must(command, args)
        try:
            parsed = json.loads(out)
        except json.JSONDecodeError as exc:
            raise LifecycleFailed(f"vibey {command} did not print JSON") from exc
        if not isinstance(parsed, dict):
            raise LifecycleFailed(f"vibey {command} did not print a JSON object")
        return parsed
