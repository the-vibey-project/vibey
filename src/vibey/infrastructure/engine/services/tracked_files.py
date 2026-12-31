# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The files git tracks in a checkout."""

from __future__ import annotations

from pathlib import Path

from vibey.infrastructure.engine.services.clean_git_env_subprocess_executor import (
    CleanGitEnvSubprocessExecutor,
)
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.tracked_files_interface import (
    TrackedFilesInterface,
)


class TrackedFiles(TrackedFilesInterface):
    def __init__(self, executor: CommandExecutorInterface | None = None) -> None:
        self._executor = executor or CleanGitEnvSubprocessExecutor()

    async def of(self, root: Path) -> tuple[str, ...]:
        """Every tracked path, or nothing where this is no git work tree."""
        listed = await self._executor.execute(("git", "-C", str(root), "ls-files", "-z"))
        if listed.returncode != 0:
            return ()
        return tuple(name for name in listed.stdout.split("\0") if name)
