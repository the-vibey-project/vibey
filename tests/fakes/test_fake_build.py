# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The BUILD fakes hold a lock, make worktrees and merge as the real adapters do."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest

from tests.application.fakes import make_job
from tests.fakes.build import (
    InMemoryIntegrationBranch,
    InMemoryIntegrationLock,
    InMemoryWorktrees,
    RecordingProvisioner,
    ScriptedGateRunner,
    ScriptedSkillsContext,
)
from tests.fakes.registry import REGISTRY
from vibey.application.engine.models.gate_result import GateResult
from vibey.application.engine.models.merge_outcome import MergeOutcome
from vibey.application.engine.models.skills_context_result import SkillsContextResult
from vibey.application.engine.services.ledger_budget_source import LedgerBudgetSource
from vibey.domain.engine.models.provision_spec import ProvisionSpec


async def test_lock_refuses_a_second_holder_and_release_is_idempotent() -> None:
    lock, project = InMemoryIntegrationLock(), uuid4()

    assert await lock.try_acquire(project, 1)
    # A handler that forgets to release blocks the next one: the old fake hid this.
    assert not await lock.try_acquire(project, 1)
    assert await lock.try_acquire(project, 2)
    await lock.release(project, 1)
    await lock.release(project, 1)

    assert await lock.try_acquire(project, 1)
    assert lock.acquired == [(project, 1), (project, 2), (project, 1)]
    assert lock.released == [(project, 1)]


async def test_lock_contention_can_be_scripted() -> None:
    lock, project = InMemoryIntegrationLock(), uuid4()
    lock.contend(project, 1)

    assert not await lock.try_acquire(project, 1)
    assert lock.held == {(project, 1)}
    assert lock.acquired == []


async def test_worktrees_create_once_and_path_for_is_stable(tmp_path: Path) -> None:
    worktrees = InMemoryWorktrees(tmp_path)
    assert worktrees.path_for("a") == tmp_path / "a"
    assert not (tmp_path / "a").exists()

    first = await worktrees.create("a", base_ref="main")
    again = await worktrees.create("a")

    assert first == again == worktrees.path_for("a")
    assert first.is_dir()
    assert worktrees.created == [("a", "main")]


async def test_worktrees_refuse_when_told_to(tmp_path: Path) -> None:
    worktrees = InMemoryWorktrees(tmp_path, refuse=LookupError("another project's branch"))

    with pytest.raises(LookupError, match="another project"):
        await worktrees.create("a")
    assert worktrees.created == []


async def test_provisioner_writes_what_the_spec_names(tmp_path: Path) -> None:
    provisioner = RecordingProvisioner()
    spec = ProvisionSpec(non_negotiables=("Never skip a test.",), plugins=())

    written = await provisioner.provision(tmp_path, spec)

    assert written
    assert all("Never skip a test." in path.read_text() for path in written)
    assert await provisioner.provision(tmp_path, spec) == ()  # already as it should be
    assert provisioner.calls == [(tmp_path, spec), (tmp_path, spec)]


async def test_gate_runner_returns_scripted_results_and_records_runs(tmp_path: Path) -> None:
    gates = ScriptedGateRunner()
    gates.fail(("pytest",), stderr="boom")

    assert await gates.run(("true",), cwd=tmp_path) == GateResult(0, "", "")
    assert await gates.run(("pytest",), cwd=tmp_path) == GateResult(1, "", "boom")
    assert gates.ran == [(("true",), tmp_path), (("pytest",), tmp_path)]
    assert gates.argvs == [("true",), ("pytest",)]


async def test_integration_branch_merges_are_idempotent_per_item(tmp_path: Path) -> None:
    conflict = MergeOutcome(ok=False, detail="conflict")
    branch = InMemoryIntegrationBranch(tmp_path, {"b": conflict})

    assert await branch.ensure() == await branch.ensure() == tmp_path / "integration"
    assert (tmp_path / "integration").is_dir()
    assert branch.ensured == 2
    assert await branch.merge_item("a") == MergeOutcome(ok=True, detail="")
    assert await branch.merge_item("b") is conflict
    assert await branch.merge_item("b") is conflict
    assert branch.merged == ["a", "b", "b"]


async def test_integration_branch_refuses_when_told_to(tmp_path: Path) -> None:
    branch = InMemoryIntegrationBranch(tmp_path, refuse=LookupError("foreign"))

    with pytest.raises(LookupError, match="foreign"):
        await branch.merge_item("a")
    assert branch.merged == []


async def test_skills_context_returns_its_packet_and_records_the_job(tmp_path: Path) -> None:
    packet = SkillsContextResult(mode="inject", status="ok", markdown="m", provenance={})
    skills, job = ScriptedSkillsContext(packet), make_job(uuid4())

    assert await skills.compile(job=job, worktree_path=tmp_path) is packet
    assert skills.calls == [(job.id, tmp_path)]


async def test_budget_source_reads_spend_from_the_in_memory_ledger() -> None:
    (registered,) = [r for r in REGISTRY if r.port.__name__ == "BudgetSourceInterface"]
    source = registered.build()

    assert isinstance(source, LedgerBudgetSource)
    budget = await source.current(uuid4(), 1)
    assert (budget.turns_spent, budget.dollars_spent) == (0, 0)
