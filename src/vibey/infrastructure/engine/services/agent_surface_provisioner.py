# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from pathlib import Path

from vibey.domain.engine.models.provision_spec import ProvisionSpec
from vibey.domain.engine.models.router_file import RouterFile
from vibey.domain.engine.services.provision import Provision
from vibey.infrastructure.engine.models.agent_surface import AgentSurface
from vibey.infrastructure.engine.models.provision_error import ProvisionError
from vibey.infrastructure.engine.services.clean_git_env_subprocess_executor import (
    CleanGitEnvSubprocessExecutor,
)
from vibey.infrastructure.engine.services.interfaces.agent_surface_provisioner_interface import (
    AgentSurfaceProvisionerInterface,
)
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)


class AgentSurfaceProvisioner(AgentSurfaceProvisionerInterface):
    def __init__(self, *, executor: CommandExecutorInterface | None = None) -> None:
        self._executor = executor or CleanGitEnvSubprocessExecutor()

    async def provision(self, worktree_path: Path, spec: ProvisionSpec) -> tuple[Path, ...]:
        block = Provision.render_block(spec)
        written: list[Path] = []
        for router in RouterFile:
            path = worktree_path / router.value
            existing = path.read_text() if path.exists() else None
            merged = Provision.merge_router(existing, block)
            if Provision.needs_write(existing, merged):
                # A tracked router belongs to the repository: its drift checks read it,
                # and the brief forbids editing it. The task prompt carries the same.
                if existing is not None and await self._tracked(worktree_path, router.value):
                    continue
                path.write_text(merged)
                written.append(path)

        if written:
            # First provision of a repo always writes routers, so the
            # artifact patterns ride along here -- preserving the
            # zero-git-calls property of an already-correct worktree.
            await self._exclude(
                worktree_path,
                [path.name for path in written] + list(AgentSurface._ARTIFACT_PATTERNS),
            )
        return tuple(written)

    async def _tracked(self, worktree_path: Path, name: str) -> bool:
        argv = ("git", "-C", str(worktree_path), "ls-files", "--error-unmatch", "--", name)
        return (await self._executor.execute(argv)).returncode == 0

    async def _exclude(self, worktree_path: Path, names: Sequence[str]) -> None:
        common_dir = await self._git_common_dir(worktree_path)
        exclude_path = common_dir / "info" / "exclude"
        exclude_path.parent.mkdir(parents=True, exist_ok=True)

        lines = exclude_path.read_text().splitlines() if exclude_path.exists() else []
        changed = False
        for name in names:
            if name not in lines:
                lines.append(name)
                changed = True
        if changed:
            exclude_path.write_text("\n".join(lines) + "\n")

    async def _git_common_dir(self, worktree_path: Path) -> Path:
        argv = ("git", "-C", str(worktree_path), "rev-parse", "--git-common-dir")
        result = await self._executor.execute(argv)
        if result.returncode != 0:
            raise ProvisionError(argv, result.stderr)
        candidate = Path(result.stdout.strip())
        return candidate if candidate.is_absolute() else (worktree_path / candidate).resolve()
