# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The doctor and one-shot `work` command tests that probe engines, on the in-memory app (#426, #428)."""

import asyncio
import sys
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from click.testing import Result
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from tests.fakes.cli import (
    FailingDoctorSection,
    FakePostgresLocalService,
    ScriptedConformance,
    ScriptedDatabaseCheck,
    ScriptedPreflights,
    ScriptedReachProbe,
    ScriptedResidency,
)
from tests.fakes.process import ScriptedSyncCommandRunner
from vibey.application.engine.contracts.conformance_check_result import ConformanceCheckResult
from vibey.application.engine.contracts.preflight_result import PreflightResult
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.local_database_doctor import LocalDatabaseDoctor
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.models.passwordless_reach_finding import (
    PasswordlessReachFinding,
)
from vibey.infrastructure.engine.models.postgres_status import PostgresStatus
from vibey.infrastructure.engine.models.reach_verdict import ReachVerdict
from vibey.infrastructure.engine.services.async_subprocess_executor import AsyncSubprocessExecutor
from vibey.infrastructure.engine.services.claude_loop_process_factory import (
    ClaudeLoopProcessFactory,
)

# Typer force-enables rich styling whenever GITHUB_ACTIONS is set, which would put escape
# codes inside option names; disable it the way Typer itself exposes.
runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


_DECLARED_CREDENTIALS = [
    (EngineId.CODEXLOOP, "OPENROUTER_API_KEY"),
    (EngineId.CLAUDELOOP, "GOOGLE_APPLICATION_CREDENTIALS"),
]


class _DoctorApp(InMemoryApp):
    """The in-memory app whose doctor probes nothing on this machine unless a test says so."""

    def composition(self, **collaborators: Any) -> CliComposition:
        passing = ScriptedReachProbe(PasswordlessReachFinding(ReachVerdict.PASS, "scripted"))
        collaborators.setdefault("engine_adapter", ScriptedPreflights().wrap)
        collaborators.setdefault(
            "database_doctor",
            LocalDatabaseDoctor(database=ScriptedDatabaseCheck(), probe=lambda: passing),
        )
        return super().composition(**collaborators)


@pytest.fixture
def app() -> InMemoryApp:
    return _DoctorApp()


def test_work_once_claudeloop_session_is_told_it_has_no_web_and_its_search_refuses(
    app: InMemoryApp,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """SP-LOOPS Phase 6: the one-shot `vibey work --provider claudeloop` DESIGN session is given
    no web grant, so, like the worker's own DESIGN session, it is told so in exactly one name,
    `VIBEY_WEB_STATE=none:not-given`. A `vibey search` or `vibey fetch` it runs then says why and
    exits 78, rather than searching the local SearXNG in its own process as a person's would."""
    from vibey.cli.engine.services.web import Web
    from vibey.domain.engine.models.session_web_state import SessionWebState

    async def seed() -> UUID:
        async with app.open_app() as resources:
            p = await resources.projects.create("cl-web", tmp_path, max_cycles=1, config={})
            await resources.projects.transition(
                p.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
            )
            return p.project_id

    environments: list[object] = []

    def recording(environment: object, **kwargs: object) -> AsyncSubprocessExecutor:
        environments.append(environment)
        return AsyncSubprocessExecutor(environment, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setenv("WEBSEARCH_SEARXNG_URL", "http://127.0.0.1:18081/fake-searxng")
    monkeypatch.setenv("VIBEY_SEARXNG_URL", "http://127.0.0.1:18080/fake-searxng")
    pid = asyncio.run(seed())

    res = runner.invoke(
        Main.app,
        ["work", str(pid), "--provider", "claudeloop"],
        obj=app.composition(claude_processes=ClaudeLoopProcessFactory(executor=recording)),
    )

    assert res.exit_code == 0, res.output
    (environment,) = environments
    env = environment.build()  # type: ignore[attr-defined]
    assert env["VIBEY_WEB_STATE"] == "none:not-given"
    assert {name for name in env if name.startswith("VIBEY_")} == {"VIBEY_WEB_STATE"}
    assert not [name for name in env if name.startswith("WEBSEARCH_") or "SEARXNG" in name]

    def never_opened(request: object, timeout: float) -> object:
        raise AssertionError("a session never searches in its own process")

    def no_hub(access: object) -> object:
        raise AssertionError("a session with no web is given no hub")

    class NeverFetches:
        def fetch(self, url: str, *, max_chars: int | None = None) -> object:
            raise AssertionError("a session never fetches in its own process")

    capsys.readouterr()
    assert Web.run_search("q", None, False, environ=env, opener=never_opened, hub=no_hub) == 78  # type: ignore[arg-type]
    assert capsys.readouterr().out == (
        f"error: web search is unavailable in this session: {SessionWebState.NOT_GIVEN}\n"
    )
    fetched = Web.run_fetch(
        "https://a.example/",
        None,
        False,
        environ=env,
        fetcher=NeverFetches(),
        hub=no_hub,  # type: ignore[arg-type]
    )
    assert fetched == 78
    assert capsys.readouterr().out == (
        f"error: fetching a web page is unavailable in this session: {SessionWebState.NOT_GIVEN}\n"
    )


def test_doctor_basic_lists_all_engines(app: InMemoryApp) -> None:
    res = runner.invoke(Main.app, ["doctor"], obj=app.composition())
    assert res.exit_code == 0, res.output
    assert "claudeloop" in res.output
    assert "postgresql" in res.output


def test_doctor_prints_the_supervisor_and_fails_on_its_fail(
    app: InMemoryApp,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#1189: a supervisor nothing runs is said out loud; a FAIL line fails the doctor."""
    res = runner.invoke(Main.app, ["doctor"], obj=app.composition())
    assert res.exit_code == 0, res.output
    assert "WARN supervisor-worker" in res.output

    res = runner.invoke(
        Main.app,
        ["doctor"],
        obj=app.composition(
            supervisor=FailingDoctorSection("FAIL supervisor-worker      installed but stopped")
        ),
    )
    assert res.exit_code == 1
    assert "FAIL supervisor-worker" in res.output


def test_doctor_prints_host_health_and_fails_on_its_fail(
    app: InMemoryApp,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The machine's weekly health record is said out loud; a FAIL line fails the doctor."""
    res = runner.invoke(Main.app, ["doctor"], obj=app.composition())
    assert res.exit_code == 0, res.output
    assert "WARN host-health" in res.output

    res = runner.invoke(
        Main.app,
        ["doctor"],
        obj=app.composition(
            host_health=FailingDoctorSection("FAIL host-health           no host-health record")
        ),
    )
    assert res.exit_code == 1
    assert "FAIL host-health" in res.output


def test_doctor_can_install_postgres_explicitly(app: InMemoryApp) -> None:
    from vibey.infrastructure.engine.models.postgres_version import PostgresVersion

    status = PostgresStatus(
        installed=True,
        running=True,
        supported=True,
        version=PostgresVersion(18, 4),
        detail="PostgreSQL 18.4 is accepting local connections",
    )
    postgres = FakePostgresLocalService(status)
    res = runner.invoke(
        Main.app,
        ["doctor", "--install-postgres", "--engine", "claudeloop"],
        obj=app.composition(
            postgres_local=lambda: postgres, engine_adapter=ScriptedPreflights().wrap
        ),
    )

    assert res.exit_code == 0, res.output
    assert postgres.installs == 1
    assert "postgresql" in res.output
    assert "READY" in res.output


def test_doctor_install_postgres_failure_exits_one(app: InMemoryApp) -> None:

    status = PostgresStatus(False, False, False, None, "could not install")
    postgres = FakePostgresLocalService(status)
    postgres.fail_install("could not install")
    res = runner.invoke(
        Main.app,
        ["doctor", "--install-postgres", "--engine", "claudeloop"],
        obj=app.composition(
            postgres_local=lambda: postgres, engine_adapter=ScriptedPreflights().wrap
        ),
    )

    assert res.exit_code == 1
    assert "could not install" in res.output


def listed_engines(output: str) -> set[str]:
    """The engine names `doctor` LISTED, which is not the same as the words it printed.

    `"qwenloop" in res.output` is a claim about the whole report, and the report opens with
    the working directory. Run the suite from a checkout whose path happens to contain an
    engine's name -- `/private/tmp/.../lane/harness-T20a-qwenloop-shell-timeout-config`, say,
    which is exactly what a storm lane for that engine is called -- and the omission test
    fails against a substring of a filesystem path while the engine table is perfectly
    correct. The test was true about the output and wrong about the thing it names, and it
    will bite every lane whose slug mentions an engine.

    An engine row begins with the engine's name at column 0, so that is what is read.
    """
    return {line.split()[0] for line in output.splitlines() if line[:1].isalnum() and line.split()}


def test_doctor_lists_the_sovereign_engine_when_it_is_switched_on(
    app: InMemoryApp,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Doctrine 8.a makes the sovereign path the preferred way to run. The worker already
    honoured `VIBEY_FEATURE_QWENLOOP`, but `doctor` read DEFAULT_DESCRIPTORS directly — so
    the one command whose job is answering "is my engine healthy?" could not see the engine
    the operator was depending on, unless they already knew to ask for it by name. A
    preferred path you cannot inspect is not a preferred path.
    """
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "1")
    res = runner.invoke(Main.app, ["doctor"], obj=app.composition())
    assert res.exit_code == 0, res.output
    assert "qwenloop" in listed_engines(res.output)
    assert "claudeloop" in listed_engines(res.output)  # the paid engines are still listed


def test_doctor_omits_the_sovereign_engine_when_it_is_off(
    app: InMemoryApp,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "0")
    res = runner.invoke(Main.app, ["doctor"], obj=app.composition())
    assert res.exit_code == 0, res.output
    assert "qwenloop" not in listed_engines(res.output)


def test_doctor_lists_claudeloop_local_when_it_is_switched_on(
    app: InMemoryApp,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "vibey.toml").write_text(
        '[engines]\nenabled = ["claudeloop", "claudeloop-local"]\n', encoding="utf-8"
    )
    monkeypatch.setenv("VIBEY_CLAUDELOOP_LOCAL_PROFILE", "ollama")
    preflights = ScriptedPreflights()

    res = runner.invoke(Main.app, ["doctor"], obj=app.composition(engine_adapter=preflights.wrap))

    assert res.exit_code == 0, res.output
    assert "claudeloop-local" in res.output
    assert ("claudeloop-local", "--profile", "ollama") in preflights.arguments
    assert ("claudeloop",) in preflights.arguments  # the paid engines are still listed


def test_doctor_omits_claudeloop_local_when_it_is_off(
    app: InMemoryApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    monkeypatch.setenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", "0")
    res = runner.invoke(
        Main.app,
        ["doctor"],
        obj=app.composition(
            engine_adapter=ScriptedPreflights(
                PreflightResult(installed=True, version="1", auth_ok=True)
            ).wrap
        ),
    )

    assert res.exit_code == 0, res.output
    assert "claudeloop-local" not in listed_engines(res.output)
    assert "claudeloop-local is declared-only now" in res.output  # the old switch says so


def test_doctor_can_be_asked_for_claudeloop_local_by_name(
    app: InMemoryApp,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    monkeypatch.delenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", raising=False)
    # The qwenloop switch notice prints ahead of the engine line, so an ambient
    # VIBEY_FEATURE_QWENLOOP would move the start of the output this asserts on.
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    res = runner.invoke(
        Main.app,
        ["doctor", "--engine", "claudeloop-local"],
        obj=app.composition(
            engine_adapter=ScriptedPreflights(
                PreflightResult(installed=True, version="1", auth_ok=True)
            ).wrap
        ),
    )

    assert res.exit_code == 0, res.output
    assert res.output.startswith("claudeloop-local")


def test_doctor_specific_engine(app: InMemoryApp) -> None:
    res = runner.invoke(
        Main.app,
        ["doctor", "--engine", "claudeloop"],
        obj=app.composition(),
    )
    assert res.exit_code == 0, res.output
    assert "claudeloop" in res.output


def test_doctor_no_detail_skips_detail_line(app: InMemoryApp) -> None:
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    fake_result = PreflightResult(installed=True, auth_ok=True, version="1.0.0", detail="")
    res = runner.invoke(
        Main.app,
        ["doctor", "--engine", "claudeloop"],
        obj=app.composition(engine_adapter=ScriptedPreflights(fake_result).wrap),
    )
    assert res.exit_code == 0, res.output
    assert "detail:" not in res.output
    assert "installed" in res.output


def test_doctor_shows_detail_when_present(app: InMemoryApp) -> None:
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    fake_result = PreflightResult(
        installed=False, auth_ok=False, version=None, detail="claude not found in PATH"
    )
    res = runner.invoke(
        Main.app,
        ["doctor", "--engine", "claudeloop"],
        obj=app.composition(engine_adapter=ScriptedPreflights(fake_result).wrap),
    )
    assert res.exit_code == 0, res.output
    assert "detail:" in res.output
    assert "claude not found in PATH" in res.output


def test_doctor_with_conformance(app: InMemoryApp) -> None:
    conformance = ScriptedConformance(
        ConformanceCheckResult(name="preflight", ok=True),
        ConformanceCheckResult(name="start_stop", ok=True),
    )
    res = runner.invoke(
        Main.app,
        ["doctor", "--conformance", "--engine", "claudeloop"],
        obj=app.composition(engine_adapter=ScriptedPreflights().wrap, conformance=conformance),
    )
    assert res.exit_code == 0, res.output
    assert "PASS" in res.output


def test_doctor_with_conformance_failure(app: InMemoryApp) -> None:
    conformance = ScriptedConformance(
        ConformanceCheckResult(name="preflight", ok=True),
        ConformanceCheckResult(name="start_stop", ok=False, detail="timed out"),
    )
    res = runner.invoke(
        Main.app,
        ["doctor", "--conformance", "--engine", "claudeloop"],
        obj=app.composition(engine_adapter=ScriptedPreflights().wrap, conformance=conformance),
    )
    assert res.exit_code == 1
    assert "FAIL" in res.output
    assert "timed out" in res.output


def _doctor_conformance_with_poll_env(
    app: InMemoryApp, poll_env: str
) -> tuple[Result, ScriptedConformance]:
    """Run `doctor --conformance` against a faked engine with `VIBEY_CONFORMANCE_POLL_SECONDS`
    set as given; returns the CLI result and the conformance it called."""
    conformance = ScriptedConformance()
    res = runner.invoke(
        Main.app,
        ["doctor", "--conformance", "--engine", "claudeloop"],
        env={"VIBEY_CONFORMANCE_POLL_SECONDS": poll_env},
        obj=app.composition(engine_adapter=ScriptedPreflights().wrap, conformance=conformance),
    )
    return res, conformance


def test_doctor_conformance_waits_the_default_window_when_none_is_declared(
    app: InMemoryApp,
) -> None:
    from vibey.application.engine.services.conformance import Conformance

    res, conformance = _doctor_conformance_with_poll_env(app, "")
    assert res.exit_code == 0, res.output
    assert conformance.calls[-1]["run_dir_poll_seconds"] == Conformance.DEFAULT_RUN_DIR_POLL_SECONDS


def test_doctor_conformance_waits_the_window_the_operator_declared(app: InMemoryApp) -> None:
    res, conformance = _doctor_conformance_with_poll_env(app, "420")
    assert res.exit_code == 0, res.output
    assert conformance.calls[-1]["run_dir_poll_seconds"] == 420.0


def test_doctor_conformance_refuses_a_bad_window_before_touching_an_engine(
    app: InMemoryApp,
) -> None:
    res, conformance = _doctor_conformance_with_poll_env(app, "soon")
    assert res.exit_code == 2
    assert "VIBEY_CONFORMANCE_POLL_SECONDS" in res.output
    assert conformance.calls == []


def _doctor_with_ollama_line(
    app: InMemoryApp, env: dict[str, str]
) -> tuple[Result, ScriptedResidency]:
    """Run `doctor` against a faked engine and a faked Ollama residency line."""
    residency = ScriptedResidency()
    res = runner.invoke(
        Main.app,
        ["doctor", "--engine", "claudeloop"],
        env=env,
        obj=app.composition(engine_adapter=ScriptedPreflights().wrap, ollama_residency=residency),
    )
    return res, residency


def test_doctor_says_what_ollama_is_holding_when_a_local_engine_is_on(app: InMemoryApp) -> None:
    res, residency = _doctor_with_ollama_line(app, {"VIBEY_FEATURE_GPTOSSLOOP": "1"})
    assert "ollama   WARN: sentinel residency line" in res.output
    assert residency.asked == 1


def test_doctor_says_nothing_of_ollama_when_every_local_engine_is_off(app: InMemoryApp) -> None:
    res, residency = _doctor_with_ollama_line(
        app,
        {
            "VIBEY_FEATURE_GPTOSSLOOP": "0",
            "VIBEY_FEATURE_QWENLOOP": "0",
            "VIBEY_FEATURE_CLAUDELOOP_LOCAL": "0",
        },
    )
    assert "sentinel residency line" not in res.output
    assert residency.asked == 0


def test_doctor_record_persists_preflight_only(app: InMemoryApp, tmp_path: Path) -> None:
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("doc-rec-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    res = runner.invoke(
        Main.app,
        ["doctor", "--record", "--engine", "claudeloop"],
        obj=app.composition(
            engine_adapter=ScriptedPreflights(
                PreflightResult(installed=True, version="9.9.9", auth_ok=True)
            ).wrap
        ),
    )
    assert res.exit_code == 0, res.output
    assert "recorded preflight for claudeloop" in res.output

    async def check() -> None:
        async with app.open_app() as resources:
            latest = await resources.projects.get_latest()
            assert latest is not None
            record = await resources.engine_health_repo.get(latest.project_id, "claudeloop")
            assert record is not None
            assert record.version == "9.9.9"
            assert record.conformance_ok is False

    asyncio.run(check())


def test_doctor_sovereign_fit_fails_when_the_probe_never_answers(
    app: InMemoryApp, tmp_path: Path
) -> None:
    probe = ScriptedSyncCommandRunner()
    probe.timeout_on((sys.executable,))
    output = tmp_path / "fit.json"

    result = runner.invoke(
        Main.app,
        ["doctor", "--sovereign-fit", "--fit-output", str(output), "--engine", "claudeloop"],
        obj=app.composition(runner=probe, engine_adapter=ScriptedPreflights().wrap),
    )

    assert result.exit_code == 0, result.output
    assert "sovereign fit FAIL" in result.output
    assert "timed out" in result.output


@pytest.mark.parametrize("probe_returncode", [0, 2])
@pytest.mark.parametrize("probe_stderr", ["", "probe failed"])
def test_doctor_sovereign_fit_uses_the_current_interpreter_and_fixed_probe(
    app: InMemoryApp,
    tmp_path: Path,
    probe_returncode: int,
    probe_stderr: str,
) -> None:
    """The portable probe must run from this environment, not an arbitrary PATH python."""
    probe = ScriptedSyncCommandRunner(
        {(sys.executable,): CommandResult(probe_returncode, "{}\n", probe_stderr)}
    )
    output = tmp_path / "fit.json"
    missing = ScriptedPreflights(PreflightResult(installed=False, version=None, auth_ok=False))
    result = runner.invoke(
        Main.app,
        ["doctor", "--sovereign-fit", "--fit-output", str(output), "--engine", "claudeloop"],
        obj=app.composition(runner=probe, engine_adapter=missing.wrap),
    )

    assert result.exit_code == 0, result.output
    probe_argv = probe.calls[-1]
    assert probe_argv[0] == sys.executable
    assert probe_argv[-2] == "--record"
    assert probe_argv[-1] == str(output)
    assert probe_argv[1].endswith("scripts/sovereign_probe.py")
    expected = "sovereign fit PASS" if probe_returncode == 0 else "sovereign fit FAIL"
    assert expected in result.output


def test_doctor_record_with_conformance_grants_eligibility(
    app: InMemoryApp, tmp_path: Path
) -> None:
    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("doc-conf-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    res = runner.invoke(
        Main.app,
        ["doctor", "--conformance", "--record", "--engine", "claudeloop"],
        obj=app.composition(
            engine_adapter=ScriptedPreflights().wrap, conformance=ScriptedConformance()
        ),
    )
    assert res.exit_code == 0, res.output
    assert "recorded engine_health for claudeloop" in res.output

    async def check() -> None:
        async with app.open_app() as resources:
            latest = await resources.projects.get_latest()
            assert latest is not None
            record = await resources.engine_health_repo.get(latest.project_id, "claudeloop")
            assert record is not None
            assert record.conformance_ok is True

    asyncio.run(check())


def test_doctor_record_without_projects_exits_1(app: InMemoryApp) -> None:
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    res = runner.invoke(
        Main.app,
        ["doctor", "--record", "--engine", "claudeloop"],
        obj=app.composition(
            engine_adapter=ScriptedPreflights(
                PreflightResult(installed=True, version="1.0.0", auth_ok=True)
            ).wrap
        ),
    )
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_doctor_record_specific_project(app: InMemoryApp, tmp_path: Path) -> None:
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    async def seed() -> UUID:
        async with app.open_app() as resources:
            older = await resources.projects.create(
                "rec-older", tmp_path / "older", max_cycles=1, config={}
            )
            await resources.projects.create(
                "rec-newer", tmp_path / "newer", max_cycles=1, config={}
            )
            return older.project_id

    older_id = asyncio.run(seed())
    res = runner.invoke(
        Main.app,
        ["doctor", "--record", "--engine", "claudeloop", "--project", str(older_id)],
        obj=app.composition(
            engine_adapter=ScriptedPreflights(
                PreflightResult(installed=True, version="1.0.0", auth_ok=True)
            ).wrap
        ),
    )
    assert res.exit_code == 0, res.output

    async def check() -> None:
        async with app.open_app() as resources:
            record = await resources.engine_health_repo.get(older_id, "claudeloop")
            assert record is not None

    asyncio.run(check())


@pytest.mark.parametrize(("engine", "credential"), _DECLARED_CREDENTIALS)
def test_doctor_record_probes_and_conforms_with_the_target_projects_environment(
    app: InMemoryApp,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    engine: EngineId,
    credential: str,
) -> None:
    monkeypatch.setenv(credential, "declared-secret")

    async def seed() -> UUID:
        async with app.open_app() as resources:
            project = await resources.projects.create(
                "doctor-env-proj",
                tmp_path,
                max_cycles=1,
                config={"engine_environment": {"engines": {engine.value: [credential]}}},
            )
            # A newer project without the declaration: --project must pick the older.
            await resources.projects.create("other-proj", tmp_path / "o", max_cycles=1, config={})
            return project.project_id

    project_id = asyncio.run(seed())
    preflights, conformance = ScriptedPreflights(), ScriptedConformance()
    res = runner.invoke(
        Main.app,
        [
            "doctor",
            "--conformance",
            "--record",
            "--engine",
            engine.value,
            "--project",
            str(project_id),
        ],
        obj=app.composition(engine_adapter=preflights.wrap, conformance=conformance),
    )

    assert res.exit_code == 0, res.output
    assert preflights.probed[engine.value].get(credential) == "declared-secret"
    assert conformance.environments[engine.value].get(credential) == "declared-secret"
    assert "VIBEY_PG_URL" not in preflights.probed[engine.value]


def test_doctor_without_record_probes_with_the_default_environment(
    app: InMemoryApp,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No --record, no target project: nothing declares anything, so nothing extra."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "undeclared-secret")
    preflights = ScriptedPreflights()
    res = runner.invoke(
        Main.app,
        ["doctor", "--engine", "codexloop"],
        obj=app.composition(engine_adapter=preflights.wrap),
    )

    assert res.exit_code == 0, res.output
    assert "OPENROUTER_API_KEY" not in preflights.probed["codexloop"]


def test_doctor_fails_when_the_app_database_admits_a_passwordless_login(
    app: InMemoryApp,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("VIBEY_PG_URL", "postgresql://vibey@127.0.0.1:1/vibey")
    probe = ScriptedReachProbe(
        PasswordlessReachFinding(ReachVerdict.FAIL, "accepts a password-less login")
    )
    database = LocalDatabaseDoctor(database=ScriptedDatabaseCheck(), probe=lambda: probe)

    res = runner.invoke(
        Main.app,
        ["doctor", "--engine", "claudeloop"],
        obj=app.composition(engine_adapter=ScriptedPreflights().wrap, database_doctor=database),
    )

    # A failure, not a warning: scram-sha-256 is the only way in (sub-doctrine 10.j).
    assert res.exit_code == 1, res.output
    assert "FAIL db-passwordless" in res.output
    assert "accepts a password-less login" in res.output
    assert probe.probed == ["postgresql://vibey@127.0.0.1:1/vibey"]


def test_doctor_says_it_could_not_check_without_a_dsn(
    app: InMemoryApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("VIBEY_PG_URL", raising=False)
    res = runner.invoke(
        Main.app,
        ["doctor", "--engine", "claudeloop"],
        obj=app.composition(database_doctor=LocalDatabaseDoctor()),
    )

    assert res.exit_code == 0, res.output
    assert "UNKNOWN db-passwordless" in res.output
    assert "VIBEY_PG_URL is not set" in res.output
