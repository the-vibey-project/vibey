# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-cluster preflight's tests, which stay on a real PostgreSQL (#428): `doctor
--cluster` asks whether the database answers and is migrated, which a fake cannot."""

import asyncio
import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tests.db_roles import TestDatabaseRoles
from tests.fakes.cli import PassingDatabaseSecurity
from tests.fakes.process import FakeExecutableLocator
from tests.support.scratch_schema import ScratchSchema
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition

pytestmark = pytest.mark.integration
# Typer force-enables rich ANSI styling whenever GITHUB_ACTIONS is set
# (typer/rich_utils.py), which CI always has and a local shell never does.
# That embeds escape codes inside option names, breaking plain substring
# checks against --help output -- disable it the way Typer itself exposes.
runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


_EVERY_ENGINE_ON_PATH = FakeExecutableLocator(
    {
        name: f"/app/.venv/bin/{name}"
        for name in ("claudeloop", "codexloop", "gptossloop", "qwenloop", "claude", "codex")
    }
)


# Every variable cluster_preflight.ENGINE_API_KEY_ENVS accepts, so a developer's
# own shell cannot decide these tests.
_ENGINE_KEY_VARS = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "OPENAI_API_KEY",
    "AZURE_OPENAI_API_KEY",
    "CODEX_API_KEY",
)


@pytest.fixture(autouse=True)
async def _use_test_database(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[None]:
    """An empty schema for each test, and the worker's migrated one back afterwards, so no
    later test on this worker depends on whether this one migrated (vibey#1961)."""
    url = os.environ.get(
        "VIBEY_TEST_DATABASE_URL",
        f"postgresql://{os.environ.get('USER', 'postgres')}@localhost:5432/vibey_test",
    )
    monkeypatch.setenv("VIBEY_PG_URL", url)

    scratch = ScratchSchema(
        url, TestDatabaseRoles.from_environ(os.environ), BootstrapSupport.migrations_dir()
    )
    async with scratch.emptied():
        yield


def test_doctor_cluster_passes_against_a_migrated_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The in-cluster preflight is a different question from engine health:
    it asks whether this deployment is wired correctly at all."""

    async def migrate() -> None:
        async with BootstrapSupport.build_app():
            pass

    asyncio.run(migrate())
    monkeypatch.chdir(tmp_path)
    for var in _ENGINE_KEY_VARS:
        monkeypatch.delenv(var, raising=False)

    # Every engine on PATH and no key: the default chart install on the image
    # since ADR-0037, which bundles every runner. Not a fault -- the worker was
    # never told to use an engine.
    res = runner.invoke(
        Main.app,
        ["doctor", "--cluster"],
        obj=CliComposition(
            locator=_EVERY_ENGINE_ON_PATH, database_security=PassingDatabaseSecurity()
        ),
    )

    assert res.exit_code == 0, res.output
    assert "PASS engine-auth" in res.output
    assert "PASS database" in res.output
    assert "PASS migrations" in res.output


def test_doctor_cluster_holds_the_worker_to_its_engines_allow_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same install told `--engines claudeloop` with no key mounted is the
    misconfiguration this check exists for: Ready, and no BUILD job can run."""
    monkeypatch.chdir(tmp_path)
    for var in _ENGINE_KEY_VARS:
        monkeypatch.delenv(var, raising=False)

    res = runner.invoke(
        Main.app,
        ["doctor", "--cluster", "--engines", "claudeloop", "--provider", "scripted"],
        obj=CliComposition(
            locator=_EVERY_ENGINE_ON_PATH, database_security=PassingDatabaseSecurity()
        ),
    )

    assert res.exit_code == 1
    assert "FAIL engine-auth" in res.output
    assert "installed but unauthenticated: claudeloop" in res.output
