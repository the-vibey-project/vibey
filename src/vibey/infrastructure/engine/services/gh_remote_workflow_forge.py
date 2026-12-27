# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
import tempfile
from pathlib import Path

from vibey.application.engine.services.interfaces.remote_workflow_forge_interface import (
    RemoteWorkflowForgeInterface,
)
from vibey.domain.engine.models.remote_report import RemoteReport
from vibey.domain.engine.models.workflow_run import WorkflowRun
from vibey.domain.engine.services.remote_command import RemoteCommand
from vibey.infrastructure.engine.models.gh_workflows import GhWorkflows
from vibey.infrastructure.engine.models.gh_workflows_error import GhWorkflowsError
from vibey.infrastructure.engine.services.gh_cli_subprocess_executor import GhCliSubprocessExecutor
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.gh_remote_workflow_forge_interface import (
    GhRemoteWorkflowForgeInterface,
)
from vibey.infrastructure.engine.services.interfaces.remote_workflows_settings_interface import (
    RemoteWorkflowsSettingsInterface,
)


class GhRemoteWorkflowForge(GhRemoteWorkflowForgeInterface, RemoteWorkflowForgeInterface):
    """Implements `application/interfaces/remote_command.py::RemoteWorkflowForge` over `gh`."""

    def __init__(
        self,
        settings: RemoteWorkflowsSettingsInterface,
        *,
        executor: CommandExecutorInterface | None = None,
        gh: str = "gh",
    ) -> None:
        self._settings = settings
        self._executor: CommandExecutorInterface = executor or GhCliSubprocessExecutor()
        self._gh = gh

    async def dispatch(self, command: RemoteCommand) -> None:
        argv = (
            self._gh,
            "workflow",
            "run",
            self._settings.workflow,
            *self._settings.repo_args(),
            *(("--ref", self._settings.ref) if self._settings.ref else ()),
            "-f",
            f"request={command.request_id}",
            "-f",
            f"argv={json.dumps(list(command.argv))}",
        )
        result = await self._executor.execute(argv)
        if result.returncode:
            raise GhWorkflowsError(
                f"GitHub refused to run {self._settings.workflow}: "
                + (result.stderr.strip() or result.stdout.strip() or "no reason given")[:500]
            )

    async def find(self, command_run_name: str) -> WorkflowRun | None:
        result = await self._executor.execute(
            (
                self._gh,
                "run",
                "list",
                "--workflow",
                self._settings.workflow,
                *self._settings.repo_args(),
                "--event",
                "workflow_dispatch",
                "--limit",
                str(GhWorkflows.FIND_LIMIT),
                "--json",
                "databaseId,displayTitle,status,conclusion,url",
            )
        )
        if result.returncode:
            raise GhWorkflowsError(
                "could not list the workflow's runs: " + result.stderr.strip()[:500]
            )
        for run in json.loads(result.stdout or "[]"):
            if run.get("displayTitle") == command_run_name:
                return WorkflowRun(
                    run_id=int(run["databaseId"]),
                    status=str(run.get("status", "")),
                    conclusion=run.get("conclusion") or None,
                    url=str(run.get("url", "")),
                )
        return None

    async def report(self, run_id: int) -> RemoteReport | None:
        with tempfile.TemporaryDirectory(prefix="vibey-remote-") as scratch:
            result = await self._executor.execute(
                (
                    self._gh,
                    "run",
                    "download",
                    str(run_id),
                    *self._settings.repo_args(),
                    "--name",
                    GhWorkflows.RESULT_ARTIFACT,
                    "--dir",
                    scratch,
                )
            )
            path = Path(scratch) / GhWorkflows.RESULT_FILE
            if result.returncode or not path.is_file():
                return None
            return self.read_report(path.read_text(encoding="utf-8"))

    @staticmethod
    def read_report(text: str) -> RemoteReport | None:
        """The report a run handed back, or None when it is not one (10.f: a report that
        cannot be read is never taken for the command having run)."""
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return None
        if not isinstance(data, dict):
            return None
        code, out, err = data.get("exit_code"), data.get("stdout"), data.get("stderr")
        if not isinstance(code, int) or not isinstance(out, str) or not isinstance(err, str):
            return None
        return RemoteReport(exit_code=code, stdout=out, stderr=err)
