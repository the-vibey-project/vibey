# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.fakes.build import ScriptedGateRunner
from tests.fakes.projects import InMemoryProjectRepository
from vibey.application.engine.models.gate_command_unstartable import GateCommandUnstartable
from vibey.application.engine.models.gate_result import GateResult
from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.services.worktree_naming import WorktreeNaming
from vibey.infrastructure.engine.services.interfaces.configurable_automated_review_runner_interface import (
    ConfigurableAutomatedReviewRunnerInterface,
)
from vibey.infrastructure.engine.services.subprocess_automated_review_runner import (
    SubprocessAutomatedReviewRunner,
)

NOW = datetime(2026, 8, 15, tzinfo=UTC)


async def test_subprocess_automated_review_runner_clean(tmp_path: Path) -> None:
    projects = InMemoryProjectRepository()
    proj = await projects.create("p1", tmp_path, max_cycles=5, config={})
    runner = SubprocessAutomatedReviewRunner(
        projects=projects,
        gates=ScriptedGateRunner(),
    )
    findings = await runner.run_automated_reviews(proj.project_id, 1)
    assert len(findings) == 0


async def test_subprocess_automated_review_runner_detects_security_and_code_findings(
    tmp_path: Path,
) -> None:
    projects = InMemoryProjectRepository()
    proj = await projects.create("p1", tmp_path, max_cycles=5, config={})
    sec_cmd = ("bandit", "-q", "-r", "src")
    code_cmd = ("ruff", "check", ".")
    gates = ScriptedGateRunner(
        {
            sec_cmd: GateResult(1, "", "B101: assert used"),
            code_cmd: GateResult(1, "E501: line too long", ""),
        }
    )
    runner = SubprocessAutomatedReviewRunner(
        projects=projects,
        gates=gates,
        security_commands=(sec_cmd,),
        code_review_commands=(code_cmd,),
    )
    findings = await runner.run_automated_reviews(proj.project_id, 1)
    assert len(findings) == 2

    sec = next(f for f in findings if f.category == "security")
    assert sec.severity == Severity.HIGH
    assert sec.ambiguity == Ambiguity.CLEAR
    assert "B101" in sec.text

    code = next(f for f in findings if f.category == "code_review")
    assert code.severity == Severity.MEDIUM
    assert code.ambiguity == Ambiguity.CLEAR
    assert "E501" in code.text


async def test_subprocess_automated_review_runner_unknown_project() -> None:
    runner = SubprocessAutomatedReviewRunner(
        projects=InMemoryProjectRepository(),
        gates=ScriptedGateRunner(),
    )
    with pytest.raises(LookupError):
        await runner.run_automated_reviews(uuid4(), 1)

    runner_invalid = SubprocessAutomatedReviewRunner(
        projects=object(),
        gates=ScriptedGateRunner(),
    )
    with pytest.raises(LookupError):
        await runner_invalid.run_automated_reviews(uuid4(), 1)


def test_default_code_review_command_excludes_vibey_machinery() -> None:
    """`ruff check .` at the repo root must never review .vibey worktrees
    or engine state dirs -- a stale worktree's dead code raised a real
    finding live and looped REVIEW back into BUILD."""
    (command,) = SubprocessAutomatedReviewRunner._DEFAULT_CODE_REVIEW
    assert command[:3] == ("ruff", "check", ".")
    for name in (".vibey", ".claudeloop", ".codexloop"):
        index = command.index(name)
        assert command[index - 1] == "--exclude"


def test_there_is_no_default_security_command() -> None:
    """No command is baked in, because any baked-in command names a tool AND a
    layout. `bandit -q -r <missing path>` exits 0, so a wrong default reports a
    passing security check that examined zero files -- worse than none at all."""
    assert SubprocessAutomatedReviewRunner._DEFAULT_SECURITY == ()


async def test_an_unconfigured_project_runs_no_security_command_at_all(
    tmp_path: Path,
) -> None:
    """Not `runs a command that happens to find nothing` -- runs nothing. The
    fake records every argv it is asked for, and no security tool appears."""
    projects = InMemoryProjectRepository()
    proj = await projects.create("p1", tmp_path, max_cycles=5, config={})
    gates = ScriptedGateRunner()
    runner = SubprocessAutomatedReviewRunner.from_config(
        proj.config, projects=projects, gates=gates
    )
    assert await runner.run_automated_reviews(proj.project_id, 1) == ()
    assert gates.argvs == list(SubprocessAutomatedReviewRunner._DEFAULT_CODE_REVIEW)
    assert not any(argv[0] == "bandit" for argv in gates.argvs)


def test_the_runner_satisfies_its_declared_construction_interface() -> None:
    """ADR-0016: `from_config` is a construction contract, and it is declared in
    `infrastructure/build/interfaces/` rather than only implied by the call in
    bootstrap."""
    runner = SubprocessAutomatedReviewRunner.from_config(
        {}, projects=InMemoryProjectRepository(), gates=ScriptedGateRunner()
    )
    assert isinstance(runner, ConfigurableAutomatedReviewRunnerInterface)


def _runner(config: dict[str, object]) -> SubprocessAutomatedReviewRunner:
    return SubprocessAutomatedReviewRunner.from_config(
        config, projects=InMemoryProjectRepository(), gates=ScriptedGateRunner()
    )


def test_from_config_without_a_review_object_keeps_the_defaults() -> None:
    runner = _runner({})
    assert runner._security_commands == SubprocessAutomatedReviewRunner._DEFAULT_SECURITY
    assert runner._code_review_commands == SubprocessAutomatedReviewRunner._DEFAULT_CODE_REVIEW


def test_from_config_with_partial_review_object_keeps_the_other_default() -> None:
    runner = _runner({"review": {"security_commands": [["bandit", "-q", "-r", "app"]]}})
    assert runner._security_commands == (("bandit", "-q", "-r", "app"),)
    assert runner._code_review_commands == SubprocessAutomatedReviewRunner._DEFAULT_CODE_REVIEW


def test_from_config_overrides_both_command_lists() -> None:
    runner = _runner(
        {
            "review": {
                "security_commands": [["semgrep", "--error"], ["bandit", "-r", "lib"]],
                "code_review_commands": [["eslint", "."]],
            }
        }
    )
    assert runner._security_commands == (
        ("semgrep", "--error"),
        ("bandit", "-r", "lib"),
    )
    assert runner._code_review_commands == (("eslint", "."),)


def test_from_config_honours_an_explicitly_empty_command_list() -> None:
    """`[]` disables a check; it is not the same as saying nothing. Asserted on
    `code_review_commands`, whose default is non-empty -- on `security_commands`
    an honoured `[]` and a dropped `[]` both land on `()` and prove nothing."""
    runner = _runner({"review": {"code_review_commands": []}})
    assert runner._code_review_commands == ()
    assert runner._security_commands == SubprocessAutomatedReviewRunner._DEFAULT_SECURITY


@pytest.mark.parametrize(
    ("config", "message"),
    [
        ({"review": ["security_commands"]}, "review project config must be an object"),
        (
            {"review": {"security_commands": "bandit"}},
            "review.security_commands must be a list of command arrays",
        ),
        (
            {"review": {"security_commands": ["bandit"]}},
            "review.security_commands entries must be non-empty command arrays",
        ),
        (
            {"review": {"security_commands": [[]]}},
            "review.security_commands entries must be non-empty command arrays",
        ),
        (
            {"review": {"code_review_commands": [["ruff", 3]]}},
            "review.code_review_commands arguments must be non-empty strings",
        ),
        (
            {"review": {"code_review_commands": [["ruff", ""]]}},
            "review.code_review_commands arguments must be non-empty strings",
        ),
    ],
)
def test_from_config_rejects_malformed_review_configuration(
    config: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        _runner(config)


async def test_configured_security_command_is_the_one_that_runs(tmp_path: Path) -> None:
    """The configured command must be distinct from the default, or the test
    passes even when `from_config` drops `review.security_commands` on the
    floor. `semgrep --error` is nothing this module would ever choose itself."""
    projects = InMemoryProjectRepository()
    proj = await projects.create(
        "p1",
        tmp_path,
        max_cycles=5,
        config={"review": {"security_commands": [["semgrep", "--error"]]}},
    )
    gates = ScriptedGateRunner(
        {("semgrep", "--error"): GateResult(1, "", "B105 hardcoded password")}
    )
    runner = SubprocessAutomatedReviewRunner.from_config(
        proj.config, projects=projects, gates=gates
    )
    (finding,) = await runner.run_automated_reviews(proj.project_id, 1)
    assert finding.category == "security"
    assert finding.severity == Severity.HIGH
    assert "semgrep --error" in finding.text
    assert "B105 hardcoded password" in finding.text


def _git(repo: Path, *args: str) -> str:
    identity = ("-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null")
    return subprocess.run(
        ("git", "-C", str(repo), *identity, *args), check=True, capture_output=True, text=True
    ).stdout.strip()


async def _built(tmp_path: Path, *files: str) -> tuple[InMemoryProjectRepository, UUID, Path]:
    """A repository with old files, and an integration tree in which `files` were built."""
    _git(tmp_path, "init", "-q")
    (tmp_path / "old.py").write_text("old\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "base")
    projects = InMemoryProjectRepository()
    project = await projects.create("p1", tmp_path, max_cycles=5, config={})
    naming = WorktreeNaming(project.project_id, 1)
    tree = tmp_path / naming.worktree_subpath("integration")
    base = _git(tmp_path, "rev-parse", "HEAD")
    _git(tmp_path, "worktree", "add", "-q", "-b", naming.integration_branch, str(tree))
    _git(tmp_path, "config", f"branch.{naming.integration_branch}.vibey-base", base)
    for name in files:
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        (tree / name).write_text("new\n")
    _git(tree, "add", "-A")
    _git(tree, "commit", "-qm", "built", "--allow-empty")
    return projects, project.project_id, tree


def _ruff(*files: str) -> tuple[str, ...]:
    return ("ruff", "check", "--force-exclude", "--", *files)


async def test_the_default_check_reads_only_what_the_build_changed(tmp_path: Path) -> None:
    projects, project, tree = await _built(tmp_path, "new.py", "notes.md")
    gates = ScriptedGateRunner()

    await SubprocessAutomatedReviewRunner(projects=projects, gates=gates).run_automated_reviews(
        project, 1
    )

    assert gates.argvs == [_ruff("new.py")]
    assert gates.cwds == [tree]


async def test_each_changed_file_is_checked_in_its_runners_directory(tmp_path: Path) -> None:
    projects, project, tree = await _built(tmp_path, "backend/a.py", "tools.py")
    gates = ScriptedGateRunner()
    declared = DeclaredRunner.from_config(
        {"gates": {"test_command": "uv run pytest", "working_directory": "backend"}}
    )

    await SubprocessAutomatedReviewRunner(
        projects=projects, gates=gates, declared=declared
    ).run_automated_reviews(project, 1)

    assert list(zip(gates.cwds, gates.argvs, strict=True)) == [
        (tree, _ruff("tools.py")),
        (tree / "backend", _ruff("a.py")),
    ]


async def test_a_build_that_changed_no_python_is_not_checked(tmp_path: Path) -> None:
    projects, project, _ = await _built(tmp_path, "app.ts")
    gates = ScriptedGateRunner()

    await SubprocessAutomatedReviewRunner(projects=projects, gates=gates).run_automated_reviews(
        project, 1
    )

    assert gates.argvs == []


async def test_a_configured_check_runs_as_written_on_the_built_tree(tmp_path: Path) -> None:
    projects, project, tree = await _built(tmp_path, "new.py")
    gates = ScriptedGateRunner()

    await SubprocessAutomatedReviewRunner(
        projects=projects, gates=gates, code_review_commands=(("make", "lint"),)
    ).run_automated_reviews(project, 1)

    assert (gates.argvs, gates.cwds) == ([("make", "lint")], [tree])


async def test_an_unrecorded_base_checks_the_whole_built_tree(tmp_path: Path) -> None:
    projects, project, tree = await _built(tmp_path, "new.py")
    branch = WorktreeNaming(project, 1).integration_branch
    _git(tmp_path, "config", "--unset", f"branch.{branch}.vibey-base")
    gates = ScriptedGateRunner()

    await SubprocessAutomatedReviewRunner(projects=projects, gates=gates).run_automated_reviews(
        project, 1
    )

    assert gates.argvs[0][:3] == ("ruff", "check", ".")
    assert gates.cwds == [tree]


async def test_a_diff_that_fails_checks_the_whole_built_tree(tmp_path: Path) -> None:
    projects, project, tree = await _built(tmp_path, "new.py")
    branch = WorktreeNaming(project, 1).integration_branch
    _git(tmp_path, "config", f"branch.{branch}.vibey-base", "0" * 40)
    gates = ScriptedGateRunner()

    await SubprocessAutomatedReviewRunner(projects=projects, gates=gates).run_automated_reviews(
        project, 1
    )

    assert (gates.argvs[0][:3], gates.cwds) == (("ruff", "check", "."), [tree])


@pytest.mark.parametrize("code", [0, 1])
async def test_a_declared_review_command_runs_the_whole_suite_where_its_runner_works(
    tmp_path: Path, code: int
) -> None:
    """Selah #47: REVIEW's evidence was the per-item gates; nothing ran the finished whole."""
    projects = InMemoryProjectRepository()
    proj = await projects.create("p1", tmp_path, max_cycles=5, config={})
    gates = ScriptedGateRunner({("pytest", "-q"): GateResult(code, "FAILED test_x", "")})
    runner = SubprocessAutomatedReviewRunner.from_config(
        {"gates": {"review_command": "pytest -q", "working_directory": "backend"}},
        projects=projects,
        gates=gates,
    )

    findings = await runner.run_automated_reviews(proj.project_id, 1)

    suite = [f for f in findings if f.text.startswith("Whole-suite check failed (pytest -q)")]
    assert [f.severity for f in suite] == ([Severity.HIGH] if code else [])
    assert gates.argvs[-1] == ("pytest", "-q")
    assert gates.cwds[-1] == tmp_path / "backend"


async def test_a_review_command_that_cannot_start_is_not_a_finding(tmp_path: Path) -> None:
    projects = InMemoryProjectRepository()
    proj = await projects.create("p1", tmp_path, max_cycles=5, config={})
    gates = ScriptedGateRunner(
        {("nope",): GateResult(127, "", "not found", started=False, program="nope")}
    )
    runner = SubprocessAutomatedReviewRunner.from_config(
        {"gates": {"review_command": "nope"}}, projects=projects, gates=gates
    )

    with pytest.raises(GateCommandUnstartable):
        await runner.run_automated_reviews(proj.project_id, 1)


@pytest.mark.parametrize("value", [3, "unbalanced '"])
def test_a_review_command_that_cannot_be_used_is_refused(value: object) -> None:
    with pytest.raises(ValueError, match="gates.review_command"):
        DeclaredRunner.from_config({"gates": {"review_command": value}})
