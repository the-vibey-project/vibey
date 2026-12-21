# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pathlib import Path

from vibey.infrastructure.engine.models.checkpoint import Checkpoint
from vibey.infrastructure.engine.models.git_checkpoint_error import GitCheckpointError
from vibey.infrastructure.engine.services.clean_git_env_subprocess_executor import (
    CleanGitEnvSubprocessExecutor,
)
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.git_checkpoint_interface import (
    GitCheckpointInterface,
)


class GitCheckpoint(GitCheckpointInterface):
    """Declared by `interfaces/checkpoint_interface.py`."""

    def __init__(self, executor: CommandExecutorInterface | None = None) -> None:
        self._executor = executor or CleanGitEnvSubprocessExecutor()

    async def commit(self, worktree_path: Path, message: str) -> str | None:
        where = ("git", "-C", str(worktree_path))
        await self._run((*where, "add", "--all"))
        staged = await self._executor.execute((*where, "diff", "--cached", "--quiet"))
        if staged.returncode == 0:
            return None
        # --no-verify: this is vibey's own record of a pass on the item's worktree branch,
        # never a protected branch; the pass's checks run next as build.verify (12.d).
        await self._run((*where, *Checkpoint._IDENTITY, "commit", "--no-verify", "-m", message))
        return (await self._run((*where, "rev-parse", "HEAD"))).strip()

    async def _run(self, argv: tuple[str, ...]) -> str:
        result = await self._executor.execute(argv)
        if result.returncode != 0:
            raise GitCheckpointError(f"{' '.join(argv[3:])}: {result.stderr.strip()}")
        return str(result.stdout)
