# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Three parallel items that each add a migration on the same parent: every item passes
alone, and together they leave three heads (Selah, 2027-01-01)."""

import sys
from pathlib import Path
from uuid import uuid4

import pytest

from tests.application.fakes import FakeJobRepository, make_job
from tests.application.test_build_integrate_handler import FixedClock, _EventReader
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.infrastructure.git.test_integration_branch import _naming, _run
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.build_integrate_handler import BuildIntegrateHandler
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.infrastructure.engine.services.git_worktree_manager import GitWorktreeManager
from vibey.infrastructure.engine.services.integration_branch import IntegrationBranch
from vibey.infrastructure.engine.services.subprocess_gate_runner import SubprocessGateRunner

# A migration is `migrations/<name>` holding its parents' names; a head is one nobody names.
TOOL = """
import pathlib, sys
files = {p.name: p.read_text().split() for p in pathlib.Path("migrations").iterdir()}
heads = sorted(set(files) - {parent for parents in files.values() for parent in parents})
if sys.argv[1] == "check":
    sys.exit(f"heads: {heads}" if len(heads) > 1 else 0)
if len(heads) > 1:
    pathlib.Path("migrations", "join_" + "_".join(heads)).write_text(" ".join(heads))
"""


@pytest.fixture
async def repo(tmp_path: Path) -> Path:
    (tmp_path / "migrations").mkdir()
    (tmp_path / "migrations" / "base").write_text("")
    (tmp_path / "heads.py").write_text(TOOL)
    await _run("git", "-C", str(tmp_path), "init", "-q")
    await _run("git", "-C", str(tmp_path), "config", "user.email", "t@example.com")
    await _run("git", "-C", str(tmp_path), "config", "user.name", "T")
    await _run("git", "-C", str(tmp_path), "add", "-A")
    await _run("git", "-C", str(tmp_path), "commit", "-q", "-m", "initial")
    return tmp_path


async def test_three_items_migrating_one_parent_all_integrate_without_repair(repo: Path) -> None:
    items = ("item-1", "item-2", "item-3")
    for item in items:
        worktrees = GitWorktreeManager(repo, naming=_naming())
        path = await worktrees.create(item)
        (path / "migrations" / item).write_text("base")
        await _run("git", "-C", str(path), "add", "-A")
        await _run("git", "-C", str(path), "commit", "-q", "-m", item)
    jobs = FakeJobRepository()
    integration = IntegrationBranch(repo, naming=_naming())
    handler = BuildIntegrateHandler(
        integration=integration,
        gates=SubprocessGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        declared=DeclaredRunner(reconcile=(f"{sys.executable} heads.py join",)),
    )
    check = f"{sys.executable} heads.py check"

    for item in items:
        job = make_job(uuid4())
        outcome = await handler.handle(
            _integrate(job, item, {"verification": {"commands": (check,)}})
        )
        assert isinstance(outcome, Success), outcome

    assert jobs._jobs == {}
    assert await integration.changes() == frozenset()


def _integrate(job, item, payload):  # type: ignore[no-untyped-def]
    from dataclasses import replace

    return replace(job, kind="build.integrate", work_item_id=item, payload=payload)
