# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""BUILD runs its gates where the project says its tests run."""

from pathlib import Path

from tests.application.fakes import FakeJobRepository, handle_leased
from tests.application.test_unstartable_gate import _implement, _integrate, _job, _repairs, _verify
from tests.fakes.build import ScriptedGatePrograms, ScriptedGateRunner
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from vibey.application.engine.models.defer import Defer
from vibey.domain.engine.models.declared_runner import DeclaredRunner

RUNNER = DeclaredRunner(test_command="uv run pytest", working_directory="backend")


async def test_verify_and_integrate_run_in_the_declared_directory(tmp_path: Path) -> None:
    (tmp_path / "ws" / "backend").mkdir(parents=True)
    (tmp_path / "integration" / "backend").mkdir(parents=True)
    for build, kind, directory in (
        (_verify, "build.verify", tmp_path / "ws" / "backend"),
        (_integrate, "build.integrate", None),
    ):
        jobs, gates = FakeJobRepository(), ScriptedGateRunner()
        handler = build(tmp_path, gates, jobs, InMemoryLedgerRepository(None), declared=RUNNER)
        job = _job(kind)
        jobs.seed_leased(job)

        await handle_leased(handler, job)

        ran = [cwd for argv, cwd in gates.ran if argv[0] != "git"]
        assert ran and ran[0].name == "backend"
        if directory is not None:
            assert ran[0] == directory


async def test_a_working_directory_the_work_did_not_create_is_repaired(tmp_path: Path) -> None:
    jobs, gates = FakeJobRepository(), ScriptedGateRunner()
    handler = _verify(tmp_path, gates, jobs, InMemoryLedgerRepository(None), declared=RUNNER)
    job = _job("build.verify")
    jobs.seed_leased(job)

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Defer), outcome
    assert gates.ran == []
    (repair,) = await _repairs(jobs)
    assert "working_directory 'backend'" in str(repair.payload["repair_detail"])


async def test_the_build_session_is_told_the_declared_rule(tmp_path: Path) -> None:
    handler, _ = _implement(
        tmp_path,
        FakeJobRepository(),
        ScriptedGatePrograms(),
        InMemoryLedgerRepository(None),
        declared=RUNNER,
    )

    rules = handler._rules_for(tmp_path)

    assert "`uv run pytest`" in rules and "Keep every test under tests/" in rules
    assert "nothing installed" not in rules


async def test_integrate_repairs_a_working_directory_the_merge_did_not_bring(
    tmp_path: Path,
) -> None:
    jobs, gates = FakeJobRepository(), ScriptedGateRunner()
    handler = _integrate(tmp_path, gates, jobs, InMemoryLedgerRepository(None), declared=RUNNER)
    job = _job("build.integrate")
    jobs.seed_leased(job)

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Defer), outcome
    assert gates.ran == []
    (repair,) = await _repairs(jobs)
    assert "working_directory 'backend'" in str(repair.payload["repair_detail"])
