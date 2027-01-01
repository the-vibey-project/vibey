# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The BUILD phase's ports in memory: a lock that refuses, worktrees that exist on disk,
gates and merges that answer from a script. Each records what it was asked.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

from vibey.application.engine.contracts.run_handle import RunHandle
from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.models.gate_result import GateResult
from vibey.application.engine.models.merge_outcome import MergeOutcome
from vibey.application.engine.models.skills_context_result import SkillsContextResult
from vibey.domain.engine.models.provision_spec import ProvisionSpec
from vibey.domain.engine.models.router_file import RouterFile
from vibey.domain.engine.services.provision import Provision
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine


class RecordingWakeLock:
    """Implements `WakeLockInterface`, remembering whether and how often it was held."""

    def __init__(self) -> None:
        self.holding = False
        self.times = 0

    @asynccontextmanager
    async def held(self) -> AsyncIterator[None]:
        self.holding, self.times = True, self.times + 1
        try:
            yield
        finally:
            self.holding = False


class InMemoryIntegrationLock:
    """Implements `IntegrationLockInterface`, refusing a second holder as the real one does."""

    def __init__(self) -> None:
        self.held: set[tuple[UUID, int]] = set()
        self.acquired: list[tuple[UUID, int]] = []
        self.released: list[tuple[UUID, int]] = []

    def contend(self, project_id: UUID, cycle: int) -> None:
        """Another worker holds this branch."""
        self.held.add((project_id, cycle))

    async def try_acquire(self, project_id: UUID, cycle: int) -> bool:
        key = (project_id, cycle)
        if key in self.held:
            return False
        self.held.add(key)
        self.acquired.append(key)
        return True

    async def release(self, project_id: UUID, cycle: int) -> None:
        key = (project_id, cycle)
        if key not in self.held:
            return
        self.held.remove(key)
        self.released.append(key)


class InMemoryWorktrees:
    """Implements `BuildWorktreesInterface` and `VerifyWorktreesInterface` as directories
    under `root`. Unlike the real `create`, a second one keeps the directory's files."""

    def __init__(self, root: Path, *, refuse: Exception | None = None) -> None:
        self.root = root
        self._refuse = refuse
        self.created: list[tuple[str, str]] = []

    def path_for(self, item_id: str) -> Path:
        return self.root / item_id

    async def create(self, item_id: str, *, base_ref: str = "HEAD") -> Path:
        if self._refuse is not None:
            raise self._refuse
        path = self.path_for(item_id)
        if item_id not in (made for made, _ in self.created):
            path.mkdir(parents=True, exist_ok=True)
            self.created.append((item_id, base_ref))
        return path

    async def remove(self, item_id: str) -> None:
        """Forgets the checkout; its files stay for a test to read."""
        self.created = [made for made in self.created if made[0] != item_id]


class RecordingProvisioner:
    """Implements `BuildProvisionerInterface`: the real router block, written without git."""

    def __init__(self) -> None:
        self.calls: list[tuple[Path, ProvisionSpec]] = []

    async def provision(self, worktree_path: Path, spec: ProvisionSpec) -> tuple[Path, ...]:
        self.calls.append((worktree_path, spec))
        block = Provision.render_block(spec)
        written: list[Path] = []
        for router in RouterFile:
            path = worktree_path / router.value
            existing = path.read_text() if path.exists() else None
            merged = Provision.merge_router(existing, block)
            if Provision.needs_write(existing, merged):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(merged)
                written.append(path)
        return tuple(written)


class ScriptedGateRunner:
    """Implements `GateRunnerInterface`: a result by command, else `default`."""

    def __init__(
        self,
        results: Mapping[tuple[str, ...], GateResult] | None = None,
        *,
        default: GateResult | None = None,
    ) -> None:
        self.results = dict(results or {})
        self.default = default or GateResult(0, "", "")
        self.ran: list[tuple[tuple[str, ...], Path]] = []

    def fail(self, argv: tuple[str, ...], stdout: str = "", stderr: str = "") -> None:
        self.results[argv] = GateResult(1, stdout, stderr)

    @property
    def argvs(self) -> list[tuple[str, ...]]:
        return [argv for argv, _ in self.ran]

    @property
    def cwds(self) -> list[Path]:
        return [cwd for _, cwd in self.ran]

    async def run(self, argv: tuple[str, ...], *, cwd: Path) -> GateResult:
        self.ran.append((argv, cwd))
        return self.results.get(argv, self.default)


class ScriptedGatePrograms:
    """Implements `GateProgramsInterface`: what is in `missing` cannot be found."""

    def __init__(self, *missing: str) -> None:
        self.missing = set(missing)
        self.asked: list[tuple[str, ...]] = []

    def unresolved(self, programs: Sequence[str]) -> tuple[str, ...]:
        self.asked.append(tuple(programs))
        return tuple(program for program in programs if program in self.missing)


class InMemoryIntegrationBranch:
    """Implements `IntegrationBranchInterface`: clean merges unless an outcome is scripted."""

    def __init__(
        self,
        root: Path,
        outcomes: Mapping[str, MergeOutcome] | None = None,
        *,
        default: MergeOutcome | None = None,
        refuse: Exception | None = None,
    ) -> None:
        self.root = root
        self._outcomes = dict(outcomes or {})
        self._default = default or MergeOutcome(ok=True, detail="")
        self._refuse = refuse
        self.ensured = 0
        self.merged: list[str] = []
        self.undone: list[str] = []
        self.absorbed: list[str] = []

    async def ensure(self) -> Path:
        self.ensured += 1
        path = self.root / "integration"
        path.mkdir(parents=True, exist_ok=True)
        return path

    async def merge_item(self, item_id: str) -> MergeOutcome:
        if self._refuse is not None:
            raise self._refuse
        self.merged.append(item_id)
        # The same item answers the same way every time it is merged.
        return self._outcomes.setdefault(item_id, self._default)

    async def undo_merge(self, item_id: str) -> bool:
        self.undone.append(item_id)
        return True

    async def changes(self) -> frozenset[str]:
        return frozenset()

    async def absorb(self, item_id: str, before: frozenset[str]) -> None:
        self.absorbed.append(item_id)


class ScriptedSkillsContext:
    """Implements `SkillsContextCompilerInterface` with one prepared packet."""

    def __init__(self, result: SkillsContextResult) -> None:
        self._result = result
        self.calls: list[tuple[UUID, Path]] = []

    async def compile(self, *, job: object, worktree_path: Path) -> SkillsContextResult:
        self.calls.append((job.id, worktree_path))  # type: ignore[attr-defined]
        return self._result


class BuildingEngine(ScriptedEngine):
    """A `ScriptedEngine` whose implement runs leave a file in their BUILD worktree, as a
    real one does: a run that claims completion and changes nothing is refused."""

    async def start(self, spec: RunSpec) -> RunHandle:
        worktree = spec.worktree_path
        if "worktrees" in worktree.parts and not spec.prompt.startswith("Review work item"):
            (worktree / f"built-{worktree.name}.txt").write_text("built\n", encoding="utf-8")
        return await super().start(spec)


class ScriptedCheckoutSetup:
    """Implements `CheckoutSetupInterface`: ready unless given a failure."""

    def __init__(self, failure: GateResult | None = None) -> None:
        self.failure = failure
        self.calls: list[tuple[Path, str]] = []

    async def ensure(self, directory: Path, command: str) -> GateResult | None:
        self.calls.append((directory, command))
        return self.failure


class ScriptedCheckoutServices:
    """Services that answer with `failure`, and say which checkouts were asked."""

    def __init__(self, failure: GateResult | None = None) -> None:
        self.failure = failure
        self.ensured: list[Path] = []
        self.released: list[Path] = []

    async def ensure(self, directory: Path) -> GateResult | None:
        self.ensured.append(directory)
        return self.failure

    async def release(self, directory: Path) -> GateResult | None:
        self.released.append(directory)
        return self.failure
