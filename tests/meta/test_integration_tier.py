# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The default tier runs with nothing running (#400).

A plain selection without the `integration` marker must reach no outside service, so the
database is built only for a session that selected a test which needs it.
"""

import ast
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.support.base_dsn import BaseDsn
from tests.support.server_dsn import ServerDsn

_TESTS = Path(__file__).resolve().parents[1]
_REPO = _TESTS.parent
_UNREACHABLE = "postgresql://nobody@127.0.0.1:1/none"
_OPENS_A_DATABASE = (
    "asyncpg.connect(",
    "asyncpg.create_pool(",
    "build_app(",
    "VIBEY_TEST_DATABASE_URL",
)
# Marked by directory (their conftest.py), or never run by default.
_MARKED_OR_OPT_IN = ("infrastructure/db/", "contracts/", "live/", "meta/")
# Modules that name one of the strings above but are not database modules as a whole.
PER_TEST_MODULES: dict[str, str] = {
    "cli/engine/services/test_pytest_harness_route.py": "names it as data; opens nothing",
    "infrastructure/bootstrap/composition_roots/engine/test_service_mode_composition.py": (
        "builds the app over the in-memory resources factory; opens nothing"
    ),
    "cli/test_serve_cli.py": "marks its database tests one by one; the rest need none",
    "infrastructure/hub/test_hub_live.py": "marks its database tests one by one; the rest need none",
    "infrastructure/hub/test_hub_pairing.py": "marks its database tests one by one; the rest need none",
    "infrastructure/hub/test_web_audit.py": "marks its database tests one by one; the rest need none",
    "infrastructure/test_cluster_preflight.py": "marks its database tests one by one; the rest need none",
    "domain/test_domain_purity.py": "plants the call in a file for the purity walk to find",
    "domain/test_test_harness_protocol.py": "names it as data; opens nothing",
    "domain/test_test_run_record.py": "names it as data; opens nothing",
    "infrastructure/engines/test_engine_environment.py": "names it as data; opens nothing",
    "infrastructure/gh/test_contributor_setup.py": "names it as data; opens nothing",
    "infrastructure/test_chart_loop_services_golden.py": "names it as data; opens nothing",
    "infrastructure/test_chart_test_harness_golden.py": "names it as data; opens nothing",
    "infrastructure/bootstrap/auth/test_auth.py": "its own _build_app, over a web app",
    "infrastructure/bootstrap/composition_roots/engine/test_build_app_and_searxng.py": "replaces the pool, so it opens no database",
    "infrastructure/test_bootstrap_otlp.py": "replaces the pool, so it opens no database",
    "infrastructure/test_sovereign_surfaces.py": "replaces the pool, so it opens no database",
    "test_bootstrap.py": "port 1, and a replaced pool",
    "test_bootstrap_notification_surfaces.py": "replaces the pool, so it opens no database",
    "test_bootstrap_surface_timeouts.py": "replaces the pool, so it opens no database",
    "test_bootstrap_telemetry_caps.py": "replaces the pool, so it opens no database",
}


class TestTheDefaultTier:
    def _pytest(self, *args: str) -> "subprocess.CompletedProcess[str]":
        """An inner pytest that is its own session, pointed at a server that is not there."""
        inherited = ("_VIBEY_TEST_BASE_DSN", "VIBEY_PG_URL", "VIBEY_SHARD", "PYTEST_ADDOPTS")
        env = {
            name: value
            for name, value in os.environ.items()
            if name not in inherited and not name.startswith("PYTEST_XDIST")
        }
        env["VIBEY_TEST_DATABASE_URL"] = _UNREACHABLE
        return subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-n", "0", *args],
            cwd=_REPO,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_directory_markers_stay_in_their_directory(self) -> None:
        run = self._pytest(
            "--collect-only", "-m", "not integration", "tests/domain", "tests/infrastructure/db"
        )

        assert run.returncode == 0, run.stdout + run.stderr
        assert "tests/domain/" in run.stdout
        # A database test is in the default tier only when it needs no database: on its
        # in-memory (#437) or replayed (#438) parameter.
        database = [
            line for line in run.stdout.splitlines() if line.startswith("tests/infrastructure/db/")
        ]
        assert database
        assert [line for line in database if "[memory" not in line and "[replay" not in line] == []

    def test_the_default_tier_starts_with_nothing_running(self) -> None:
        run = self._pytest(
            "-m", "not integration and not paid", "tests/domain/test_domain_purity.py"
        )

        assert run.returncode == 0, run.stdout + run.stderr


class TestEveryDatabaseModuleIsMarked:
    def _marks_itself_integration(self, source: str) -> bool:
        return any(
            isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets)
            and "integration" in (ast.get_source_segment(source, node.value) or "")
            for node in ast.parse(source).body
        )

    def test_every_module_that_opens_the_database_is_marked(self) -> None:
        unmarked = []
        for path in sorted(_TESTS.rglob("test_*.py")):
            name = path.relative_to(_TESTS).as_posix()
            if name.startswith(_MARKED_OR_OPT_IN) or name in PER_TEST_MODULES:
                continue
            source = path.read_text(encoding="utf-8")
            opens = any(text in source for text in _OPENS_A_DATABASE)
            if opens and not self._marks_itself_integration(source):
                unmarked.append(name)

        assert unmarked == []

    def test_no_module_reads_the_database_url_at_import(self) -> None:
        # The URL is repointed at this process's own database only after collection, so a
        # module-level read would capture the shared base database instead.
        early = [
            path.relative_to(_TESTS).as_posix()
            for path in sorted(_TESTS.rglob("*.py"))
            for node in ast.parse(path.read_text(encoding="utf-8")).body
            if isinstance(node, (ast.Assign, ast.AnnAssign))
            and any(read in ast.unparse(node) for read in ("os.environ", "getenv"))
            and "VIBEY_TEST_DATABASE_URL" in ast.unparse(node)
        ]

        assert early == []


class _EmbeddedServer:
    def psql(self, statement: str) -> str:
        return " server_version_num \n--------------------\n 160002\n(1 row)\n"

    def get_uri(self) -> str:
        return "postgresql://postgres:@/postgres?host=/data/dir"


class _PgServer:
    def __init__(self) -> None:
        self.started: list[tuple[Path, str]] = []

    def get_server(self, data_dir: Path, *, cleanup_mode: str) -> _EmbeddedServer:
        self.started.append((data_dir, cleanup_mode))
        return _EmbeddedServer()


class TestWhichServerTheTierUses:
    """#467: the opt-in tier can start a throwaway PostgreSQL from the `pg-embedded` extra."""

    def test_base_dsn_resolution_order(self, tmp_path: Path) -> None:
        pgserver = _PgServer()
        data = tmp_path / ".pytest_pg"

        def resolve(**environ: str) -> tuple[str, str]:
            resolved = BaseDsn(environ, data, lambda name: pgserver).resolve()
            return resolved.dsn, resolved.source

        inherited = {"_VIBEY_TEST_BASE_DSN": "postgresql://a/x", "VIBEY_TEST_EMBEDDED_PG": "1"}
        declared = {"VIBEY_TEST_DATABASE_URL": "postgresql://b/y", "VIBEY_TEST_EMBEDDED_PG": "1"}
        assert resolve(**inherited, VIBEY_TEST_DATABASE_URL="postgresql://b/y") == (
            "postgresql://a/x",
            "_VIBEY_TEST_BASE_DSN",
        )
        assert resolve(**declared) == ("postgresql://b/y", "VIBEY_TEST_DATABASE_URL")
        assert pgserver.started == []
        assert resolve(VIBEY_TEST_EMBEDDED_PG="1") == (
            "postgresql://postgres:@/postgres?host=/data/dir",
            "an embedded pgserver, PostgreSQL 16",
        )
        assert pgserver.started == [(data, "stop")]
        assert data.is_dir()
        dsn, source = resolve()
        assert dsn.endswith("@localhost:5432/vibey_test")
        assert source == "the local default"

    def test_embedded_without_the_extra_names_the_extra(self) -> None:
        def missing(name: str) -> Any:
            raise ModuleNotFoundError(f"No module named {name!r}")

        resolver = BaseDsn({"VIBEY_TEST_EMBEDDED_PG": "1"}, Path("/data"), missing)

        with pytest.raises(RuntimeError, match="--extra pg-embedded"):
            resolver.resolve()

    def test_changing_the_database_keeps_the_socket_directory(self) -> None:
        assert ServerDsn.with_database(_EmbeddedServer().get_uri(), "clone") == (
            "postgresql://postgres:@/clone?host=/data/dir"
        )
        assert ServerDsn.with_database("postgresql://u:p@h:5432/old", "new") == (
            "postgresql://u:p@h:5432/new"
        )
