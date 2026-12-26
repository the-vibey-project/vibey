# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Real-Postgres, real-git, real-worktree end-to-end covering M6's whole
implement->verify->integrate loop: decompose -> worktree -> provision ->
implement -> gates -> diff review -> merge into the integration branch ->
post-merge gates -> ledger, driven entirely through the actual queue
(WorkerLoop), same shape as test_design_interview_end_to_end.py."""

from datetime import UTC, datetime
from pathlib import Path

import asyncpg

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.services.build_decompose_handler import BuildDecomposeHandler
from vibey.application.engine.services.build_implement_handler import BuildImplementHandler
from vibey.application.engine.services.build_integrate_handler import BuildIntegrateHandler
from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler
from vibey.application.engine.services.job_dispatcher import JobDispatcher
from vibey.application.engine.services.worker_loop import WorkerLoop
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.verification_spec import VerificationSpec
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.worktree_naming import WorktreeNaming
from vibey.infrastructure.engine.repositories.file_design_spec_repository import (
    FileDesignSpecRepository,
)
from vibey.infrastructure.engine.repositories.postgres_build_ledger import PostgresBuildLedger
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)
from vibey.infrastructure.engine.services.agent_surface_provisioner import AgentSurfaceProvisioner
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.clean_git_env_subprocess_executor import (
    CleanGitEnvSubprocessExecutor,
)
from vibey.infrastructure.engine.services.git_worktree_manager import GitWorktreeManager
from vibey.infrastructure.engine.services.integration_branch import IntegrationBranch
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine
from vibey.infrastructure.engine.services.subprocess_gate_runner import SubprocessGateRunner


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 8, 14, tzinfo=UTC)


class Decomposer:
    async def decompose(
        self, spec: DesignSpec, *, checkout: object | None = None
    ) -> tuple[WorkItem, ...]:
        return (
            WorkItem(
                item_id="skeleton",
                title="walking skeleton",
                acceptance_ids=("AC-1",),
                depends_on=(),
                est_effort=Effort.LOW,
                files_touched_hint=(),
                verification=VerificationSpec(commands=("true",), criteria_checked=("AC-1",)),
            ),
        )


async def _run(*argv: str) -> None:
    result = await CleanGitEnvSubprocessExecutor().execute(argv)
    assert result.returncode == 0, result.stderr


async def test_decompose_implement_verify_integrate_run_end_to_end_through_the_queue(
    migrated_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    await _run("git", "-C", str(repo_path), "init", "-q", "-b", "main")
    await _run("git", "-C", str(repo_path), "config", "user.email", "test@example.com")
    await _run("git", "-C", str(repo_path), "config", "user.name", "Test")
    (repo_path / "README.md").write_text("hello\n")
    await _run("git", "-C", str(repo_path), "add", "README.md")
    await _run("git", "-C", str(repo_path), "commit", "-q", "-m", "initial")
    # The live collision (project 893c4fc1, issue #963): an earlier, unrelated project
    # left its cycle-1 branches in this repository, on history of its own. Under
    # cycle-keyed names this delivery checked them out and built on them.
    await _run("git", "-C", str(repo_path), "checkout", "-q", "--orphan", "august")
    (repo_path / "README.md").write_text("an unrelated August project\n")
    await _run("git", "-C", str(repo_path), "add", "README.md")
    await _run("git", "-C", str(repo_path), "commit", "-q", "-m", "august project")
    await _run("git", "-C", str(repo_path), "branch", "vibey/1/skeleton")
    await _run("git", "-C", str(repo_path), "branch", "vibey/1/integration")
    await _run("git", "-C", str(repo_path), "checkout", "-q", "main")
    stale = await CleanGitEnvSubprocessExecutor().execute(
        ("git", "-C", str(repo_path), "rev-parse", "vibey/1/skeleton", "vibey/1/integration")
    )

    projects = PostgresProjectRepository(migrated_pool, orm=migrated_pool)
    project = await projects.create("scripted-build", repo_path, max_cycles=10, config={})
    project_id = project.project_id
    naming = WorktreeNaming(project_id, 1)
    jobs = PostgresJobRepository(migrated_pool)
    gates = PostgresHumanGateRepository(migrated_pool)
    ledger_repo = PostgresLedgerRepository(migrated_pool)
    specs = FileDesignSpecRepository(projects)

    spec = DesignSpec(
        "Ship",
        (),
        (),
        (AcceptanceCriterion("AC-1", "given", "when", "then", "fit"),),
        (),
        "walking skeleton",
    )
    await specs.save(project_id, 1, spec)

    decompose_job = await jobs.enqueue(
        EnqueueRequest(
            project_id=project_id,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.decompose",
            idempotency_key=Job.idempotency_key(project_id, 1, "build.decompose", "entry"),
        )
    )

    dispatcher = JobDispatcher(
        {
            "build.decompose": BuildDecomposeHandler(
                specs=specs, decomposer=Decomposer(), jobs=jobs
            ),
            "build.implement": BuildImplementHandler(
                worktrees=GitWorktreeManager(repo_path, naming=naming),
                provisioner=AgentSurfaceProvisioner(),
                engine=ScriptedEngine(
                    descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
                ),
                ledger=PostgresBuildLedger(ledger_repo),
                jobs=jobs,
                clock=FixedClock(),
            ),
            "build.verify": BuildVerifyHandler(
                worktrees=GitWorktreeManager(repo_path, naming=naming),
                gates=SubprocessGateRunner(),
                reviewer=ScriptedEngine(
                    descriptor=ClaudeloopLocalDescriptors.CODEXLOOP, base_dir=tmp_path / "engine"
                ),
                ledger=PostgresBuildLedger(ledger_repo),
                jobs=jobs,
                clock=FixedClock(),
            ),
            "build.integrate": BuildIntegrateHandler(
                integration=IntegrationBranch(repo_path, naming=naming),
                gates=SubprocessGateRunner(),
                ledger=PostgresBuildLedger(ledger_repo),
                jobs=jobs,
                clock=FixedClock(),
                ledger_reader=ledger_repo,
            ),
        }
    )
    worker = WorkerLoop(jobs=jobs, gates=gates, handler=dispatcher, owner="build-worker")

    assert await worker.run_once(project_id)  # build.decompose
    assert await worker.run_once(project_id)  # build.implement
    assert await worker.run_once(project_id)  # build.verify
    assert await worker.run_once(project_id)  # build.integrate

    async with migrated_pool.acquire() as conn:
        rows = await conn.fetch("SELECT kind, state FROM job WHERE project_id = $1", project_id)
    states = {row["kind"]: row["state"] for row in rows}
    assert states == {
        "build.decompose": JobState.SUCCEEDED.value,
        "build.implement": JobState.SUCCEEDED.value,
        "build.verify": JobState.SUCCEEDED.value,
        "build.integrate": JobState.SUCCEEDED.value,
    }

    integration_path = repo_path / naming.worktree_subpath("integration")
    assert integration_path.exists()

    worktree = repo_path / naming.worktree_subpath("skeleton")
    assert worktree.exists()
    assert (worktree / "CLAUDE.md").exists()
    assert (worktree / "AGENTS.md").exists()

    # The project built on its own branches, from its own base -- never the stale ones.
    for path, item in ((worktree, "skeleton"), (integration_path, "integration")):
        head = await CleanGitEnvSubprocessExecutor().execute(
            ("git", "-C", str(path), "rev-parse", "--abbrev-ref", "HEAD")
        )
        assert head.stdout.strip() == naming.branch(item) == f"vibey/{project_id.hex[:8]}/1/{item}"
        assert (path / "README.md").read_text() == "hello\n"
    untouched = await CleanGitEnvSubprocessExecutor().execute(
        ("git", "-C", str(repo_path), "rev-parse", "vibey/1/skeleton", "vibey/1/integration")
    )
    assert untouched.stdout == stale.stdout

    ledger_events = await ledger_repo.all_for_project(project_id)
    build_events = [e for e in ledger_events if e.phase is Phase.BUILD]
    assert build_events
    assert any(e.kind.value == "VerdictRendered" for e in build_events)

    decompose_record = await jobs.get(decompose_job.id)
    assert decompose_record is not None
    assert decompose_record.state is JobState.SUCCEEDED
