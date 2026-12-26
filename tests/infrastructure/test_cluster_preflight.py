# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Cluster preflight checks.

The database arms run in two tiers. The default tier gives the checks an in-memory
probe server through the declared `PostgresConnectorInterface` seam, which answers the
few statements the preflight asks and refuses any other. The `integration` tier keeps one
real-database test of each kind (connect, migrations after a bootstrap, the whole sweep),
because a check whose job is to notice a misconfigured connection is only proven by one.
"""

import os
from pathlib import Path

import asyncpg
import pytest

from tests.db_roles import TestDatabaseRoles
from tests.fakes.postgres_probe import InMemoryPostgresServer
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.models.cluster_check import ClusterCheck
from vibey.infrastructure.engine.repositories.migrator import Migrator
from vibey.infrastructure.engine.services.cluster_preflight import ClusterPreflight
from vibey.infrastructure.engine.services.engine_auth_check import EngineAuthCheck
from vibey.infrastructure.engine.services.interfaces.cluster_preflight_interface import (
    ClusterPreflightInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_auth_check_interface import (
    EngineAuthCheckInterface,
)


def _test_dsn() -> str:
    return os.environ.get(
        "VIBEY_TEST_DATABASE_URL",
        f"postgresql://{os.environ.get('USER', 'postgres')}@localhost:5432/vibey_test",
    )


_PROBE_DSN = "postgresql://probe@db.ns.svc.cluster.local:5432/vibey"


def _every_binary(binary: str) -> str:
    """The image since ADR-0037: one wheel, every runner's console script on PATH."""
    return f"/app/.venv/bin/{binary}"


def _no_binary(_binary: str) -> None:
    return None


_EVERY_KEY = {
    "ANTHROPIC_API_KEY": "x",
    "OPENAI_API_KEY": "x",
}


@pytest.mark.parametrize(
    ("dsn", "expected_ok"),
    [
        ("postgresql://u:p@db.ns.svc.cluster.local:5432/vibey", True),
        ("postgresql://u:p@localhost:5432/vibey", True),
        ("postgresql://u:p@10.96.0.10:5432/vibey", True),
        ("postgresql://u:p@[::1]:5432/vibey", True),
        ("postgresql://u:p@vibey-postgres:5432/vibey", False),
    ],
)
def test_dsn_qualification_is_judged_by_cross_namespace_resolvability(
    dsn: str, expected_ok: bool
) -> None:
    """The bare-name case is the one that shipped: it works for the worker,
    which is in the namespace, and fails for KEDA's operator, which is not."""
    assert ClusterPreflight.check_dsn_resolves_cluster_wide(dsn).ok is expected_ok


def test_dsn_without_a_host_is_a_failure_not_a_crash() -> None:
    check = ClusterPreflight.check_dsn_resolves_cluster_wide("postgresql:///vibey")
    assert not check.ok
    assert "no host" in check.detail


def test_bare_host_failure_names_the_fix() -> None:
    check = ClusterPreflight.check_dsn_resolves_cluster_wide("postgresql://u@vibey-postgres:5432/v")
    assert "svc" in check.detail


def test_root_fails_and_any_other_uid_passes() -> None:
    assert not ClusterPreflight.check_not_root(0).ok
    assert ClusterPreflight.check_not_root(10001).ok


def test_workspace_writable(tmp_path: Path) -> None:
    assert ClusterPreflight.check_workspace_writable(tmp_path).ok


def test_workspace_unwritable_reports_the_reason(tmp_path: Path) -> None:
    """A read-only or wrongly-owned volume fails at the first worktree,
    long after the pod reports Ready."""
    check = ClusterPreflight.check_workspace_writable(tmp_path / "does-not-exist")
    assert not check.ok
    assert "does-not-exist" in check.detail


def test_the_default_chart_install_passes_although_every_engine_ships() -> None:
    """The regression this check had after ADR-0037: the one wheel puts every
    paid engine on PATH, so a default install (`--provider scripted`, no
    `worker.engines`, no keys) -- the install CI deploys -- reported FAIL for
    engines the worker was never asked to use."""
    check = EngineAuthCheck(which=_every_binary).check({})
    assert check.ok, check.detail
    assert "nothing required" in check.detail
    assert "--provider scripted" in check.detail
    assert "2 engine binaries on PATH, none with an API key" in check.detail
    # The one fact a bare PASS would hide: nothing engine-driven can run.
    assert "no engine-driven (BUILD) job can run" in check.detail


def test_an_image_without_engine_binaries_passes_the_same_way() -> None:
    check = EngineAuthCheck(which=_no_binary).check({})
    assert check.ok
    assert "0 engine binaries on PATH" in check.detail


def test_without_an_allow_list_the_verdict_names_what_can_and_cannot_authenticate() -> None:
    check = EngineAuthCheck(which=_every_binary).check({"ANTHROPIC_API_KEY": "x"})
    assert check.ok
    assert "API key present: claudeloop" in check.detail
    assert "without one: codexloop" in check.detail
    assert "--engines" in check.detail


def test_without_an_allow_list_every_key_present_names_no_gap() -> None:
    check = EngineAuthCheck(which=_every_binary).check(_EVERY_KEY)
    assert check.ok
    assert "API key present: claudeloop, codexloop" in check.detail
    assert "without one" not in check.detail


def test_without_an_allow_list_a_deployment_supplied_key_map_is_honoured() -> None:
    """The port stays generic: a deployment may name its own credential for an engine."""
    api_key_envs = {
        **ClusterPreflight.ENGINE_API_KEY_ENVS,
        EngineId.CODEXLOOP: ("CODEX_MOUNTED_KEY",),
    }
    environ = {k: v for k, v in _EVERY_KEY.items() if not k.startswith("OPENAI")}
    check = EngineAuthCheck(which=_every_binary, api_key_envs=api_key_envs).check(
        {**environ, "CODEX_MOUNTED_KEY": "mounted"}
    )
    assert check.ok
    assert "API key present: claudeloop, codexloop" in check.detail
    assert "without one" not in check.detail


def test_an_allow_listed_engine_without_credentials_fails() -> None:
    """Subscription login is a TTY flow; in a cluster an engine the worker was
    told to use, with no API key, can never authenticate."""
    engines = frozenset({EngineId.CLAUDELOOP})
    check = EngineAuthCheck(which=_every_binary, allow_list=engines).check({})
    assert not check.ok
    assert "installed but unauthenticated: claudeloop" in check.detail
    assert "engineAuth.keys" in check.detail


def test_only_the_allow_list_is_judged() -> None:
    """codexloop has no key either, but the worker was not told to use it."""
    engines = frozenset({EngineId.CLAUDELOOP})
    check = EngineAuthCheck(which=_every_binary, allow_list=engines).check(
        {"ANTHROPIC_AUTH_TOKEN": "x"}
    )
    assert check.ok, check.detail
    assert check.detail == "1 engine(s) this worker uses: claudeloop; every API key present"


def test_an_allow_listed_engine_missing_from_path_fails() -> None:
    engines = frozenset({EngineId.CODEXLOOP})
    check = EngineAuthCheck(which=_no_binary, allow_list=engines).check(_EVERY_KEY)
    assert not check.ok
    assert check.detail == "required but not on PATH: codexloop"


def test_missing_and_unauthenticated_are_reported_together() -> None:
    def only_claude(binary: str) -> str | None:
        return f"/bin/{binary}" if binary == "claudeloop" else None

    engines = frozenset({EngineId.CLAUDELOOP, EngineId.CODEXLOOP})
    check = EngineAuthCheck(which=only_claude, allow_list=engines).check({})
    assert not check.ok
    assert check.detail.startswith("required but not on PATH: codexloop; ")
    assert "installed but unauthenticated: claudeloop" in check.detail


def test_every_allow_listed_engine_authenticated_passes() -> None:
    engines = frozenset(EngineId(e) for e in ("claudeloop", "codexloop"))
    check = EngineAuthCheck(which=_every_binary, allow_list=engines).check(_EVERY_KEY)
    assert check.ok
    assert "2 engine(s) this worker uses" in check.detail


def test_an_allow_listed_engine_that_takes_no_key_is_judged_on_presence_alone() -> None:
    """qwenloop runs a local model; there is no API key for it to lack."""
    engines = frozenset({EngineId.QWENLOOP})
    check = EngineAuthCheck(which=_every_binary, allow_list=engines).check({})
    assert check.ok, check.detail
    assert "(qwenloop takes no API key)" in check.detail


def test_the_claudeloop_provider_requires_claudeloop_without_an_allow_list() -> None:
    """DESIGN runs claudeloop as a subprocess under `--provider claudeloop`,
    whatever the BUILD allow-list says."""
    check = EngineAuthCheck(which=_every_binary, provider="claudeloop").check({})
    assert not check.ok
    assert "installed but unauthenticated: claudeloop" in check.detail


def test_the_provider_engine_joins_the_allow_list() -> None:
    engines = frozenset({EngineId.CODEXLOOP})
    check = EngineAuthCheck(which=_every_binary, allow_list=engines, provider="claudeloop").check(
        {"ANTHROPIC_API_KEY": "x", "CODEX_API_KEY": "x"}
    )
    assert check.ok
    assert "2 engine(s) this worker uses: claudeloop, codexloop" in check.detail


def test_the_qwenloop_provider_requires_no_engine() -> None:
    """It talks to a local Ollama over HTTP, not through the qwenloop binary."""
    check = EngineAuthCheck(which=_every_binary, provider="qwenloop").check({})
    assert check.ok
    assert "--provider qwenloop: nothing required" in check.detail


def test_an_unknown_provider_is_refused_at_construction() -> None:
    with pytest.raises(ValueError, match="provider must be one of"):
        EngineAuthCheck(which=_every_binary, provider="gpt")


def test_built_from_the_workers_flags_spelled_as_the_worker_takes_them() -> None:
    check = EngineAuthCheck.for_worker(
        engines="claudeloop, codexloop", provider=None, which=_every_binary
    ).check({"ANTHROPIC_API_KEY": "x", "OPENAI_API_KEY": "x"})
    assert check.detail.startswith("2 engine(s) this worker uses: claudeloop, codexloop")


def test_an_empty_engines_flag_means_no_allow_list_as_it_does_for_the_worker() -> None:
    """The chart omits --engines when worker.engines is "", and the worker
    reads an empty value as unset."""
    check = EngineAuthCheck.for_worker(engines="", provider="scripted", which=_every_binary)
    assert "nothing required" in check.check({}).detail


def test_an_unknown_engine_in_the_flag_is_refused() -> None:
    with pytest.raises(ValueError, match="not a valid EngineId"):
        EngineAuthCheck.for_worker(engines="claudeloop,gpt", provider=None, which=_every_binary)


@pytest.mark.parametrize("retired", ["cursorloop", "agyloop"])
def test_a_retired_engine_in_the_flag_is_refused_naming_adr_0078(retired: str) -> None:
    with pytest.raises(ValueError, match=rf"'{retired}' is not a valid EngineId -- .*ADR-0078"):
        EngineAuthCheck.for_worker(
            engines=f"claudeloop,{retired}", provider=None, which=_every_binary
        )


def test_the_classes_satisfy_their_declared_interfaces() -> None:
    engine_auth = EngineAuthCheck(which=_no_binary)
    assert isinstance(engine_auth, EngineAuthCheckInterface)
    assert isinstance(ClusterPreflight(engine_auth=engine_auth), ClusterPreflightInterface)


@pytest.mark.integration
async def test_database_check_connects_and_hands_back_the_connection() -> None:
    check, conn = await ClusterPreflight.check_database(_test_dsn())
    assert check.ok
    assert conn is not None
    await conn.close()


async def test_database_check_connects_to_the_probe_and_hands_back_the_connection() -> None:
    server = InMemoryPostgresServer()
    check, conn = await ClusterPreflight.check_database(_PROBE_DSN, connector=server.connector())
    assert check.ok and "PostgreSQL 17" in check.detail
    assert server.dsns == [_PROBE_DSN]
    assert conn is server.connections[0] and not server.connections[0].closed


async def test_database_check_reports_an_unreachable_host() -> None:
    server = InMemoryPostgresServer(reachable=False)
    check, conn = await ClusterPreflight.check_database(_PROBE_DSN, connector=server.connector())
    assert not check.ok
    assert conn is None
    assert "cannot connect: connection refused" in check.detail


async def test_database_check_reports_an_unsupported_server() -> None:
    server = InMemoryPostgresServer(server_version_num="130023")
    check, conn = await ClusterPreflight.check_database(_PROBE_DSN, connector=server.connector())
    assert not check.ok
    assert conn is not None
    assert "below" in check.detail


async def test_database_check_reports_an_unreadable_server_version() -> None:
    server = InMemoryPostgresServer(server_version_num="unknown")
    check, conn = await ClusterPreflight.check_database(_PROBE_DSN, connector=server.connector())
    assert not check.ok
    assert conn is not None
    assert "unreadable" in check.detail


async def test_database_check_closes_when_version_query_fails() -> None:
    server = InMemoryPostgresServer(version_error=asyncpg.PostgresError("version query failed"))
    check, conn = await ClusterPreflight.check_database(_PROBE_DSN, connector=server.connector())
    assert not check.ok
    assert conn is None
    assert "version check failed" in check.detail
    assert server.connections[0].closed is True


@pytest.mark.integration
async def test_migrations_report_applied_versions_after_bootstrap() -> None:
    # Explicit url: build_app() otherwise reads VIBEY_PG_URL, which this
    # module does not set, and the fallback silently targets a database
    # named after the current user -- which happens to work on a dev box
    # with a trusting local Postgres and fails on CI.
    async with BootstrapSupport.build_app(url=_test_dsn()):
        pass
    conn = await asyncpg.connect(_test_dsn())
    try:
        check = await ClusterPreflight.check_migrations(conn, BootstrapSupport.migrations_dir())
    finally:
        await conn.close()
    assert check.ok, check.detail
    assert "applied" in check.detail


async def test_migrations_report_applied_versions_on_the_probe_server() -> None:
    versions = {m.version for m in Migrator.discover_migrations(BootstrapSupport.migrations_dir())}
    conn = await InMemoryPostgresServer(applied=versions).connector().connect(_PROBE_DSN)
    check = await ClusterPreflight.check_migrations(conn, BootstrapSupport.migrations_dir())
    assert check.ok, check.detail
    assert check.detail == f"{len(versions)} applied"


@pytest.mark.integration
async def test_migrations_flag_a_version_the_database_has_not_seen(tmp_path: Path) -> None:
    """An image newer than its database is a real deployment state: the
    worker applies migrations at startup, so a pending one means startup
    did not finish."""
    # Explicit url: build_app() otherwise reads VIBEY_PG_URL, which this
    # module does not set, and the fallback silently targets a database
    # named after the current user -- which happens to work on a dev box
    # with a trusting local Postgres and fails on CI.
    async with BootstrapSupport.build_app(url=_test_dsn()):
        pass
    for sql in sorted(BootstrapSupport.migrations_dir().glob("*.sql")):
        (tmp_path / sql.name).write_text(sql.read_text())
    (tmp_path / "9999_from_a_newer_image.sql").write_text("SELECT 1;")

    conn = await asyncpg.connect(_test_dsn())
    try:
        check = await ClusterPreflight.check_migrations(conn, tmp_path)
    finally:
        await conn.close()
    assert not check.ok
    assert "9999_from_a_newer_image" in check.detail


async def test_migrations_flag_a_version_the_probe_server_has_not_seen(tmp_path: Path) -> None:
    versions = {m.version for m in Migrator.discover_migrations(BootstrapSupport.migrations_dir())}
    for sql in sorted(BootstrapSupport.migrations_dir().glob("*.sql")):
        (tmp_path / sql.name).write_text(sql.read_text())
    (tmp_path / "9999_from_a_newer_image.sql").write_text("SELECT 1;")
    conn = await InMemoryPostgresServer(applied=versions).connector().connect(_PROBE_DSN)
    check = await ClusterPreflight.check_migrations(conn, tmp_path)
    assert not check.ok
    assert check.detail == "pending: 9999_from_a_newer_image"


async def test_migrations_without_any_files_is_a_failure(tmp_path: Path) -> None:
    conn = await InMemoryPostgresServer().connector().connect(_PROBE_DSN)
    check = await ClusterPreflight.check_migrations(conn, tmp_path)
    assert not check.ok
    assert "no migrations found" in check.detail


async def test_migrations_on_a_database_with_no_schema_migration_table() -> None:
    """The state a database is in before anything has ever migrated it."""
    missing = asyncpg.UndefinedTableError('relation "schema_migration" does not exist')
    conn = await InMemoryPostgresServer(migrations_error=missing).connector().connect(_PROBE_DSN)
    check = await ClusterPreflight.check_migrations(conn, BootstrapSupport.migrations_dir())
    assert not check.ok
    assert "unreadable" in check.detail


@pytest.mark.integration
async def test_full_preflight_against_a_live_database(tmp_path: Path) -> None:
    # Explicit url: build_app() otherwise reads VIBEY_PG_URL, which this
    # module does not set, and the fallback silently targets a database
    # named after the current user -- which happens to work on a dev box
    # with a trusting local Postgres and fails on CI.
    async with BootstrapSupport.build_app(url=_test_dsn()):
        pass
    # Every engine on PATH and no key: the default chart install on the
    # ADR-0037 image, which must pass the whole sweep. The sweep connects as the
    # application role, as the chart's workloads do (ADR-0055); whether the server
    # admits a password-less owner depends on the machine, so that probe is stubbed.
    from vibey.infrastructure.engine.models.auth_verdict import AuthVerdict
    from vibey.infrastructure.engine.models.local_auth_finding import LocalAuthFinding
    from vibey.infrastructure.engine.services.database_security_checks import DatabaseSecurityChecks

    class _Refused:
        def endpoints(self, app_url: str) -> tuple[tuple[str, int], ...]:
            return ()

        async def probe(self, app: object, app_url: str) -> LocalAuthFinding:
            return LocalAuthFinding(AuthVerdict.PASS, "refused")

    # A test earlier on this worker may have dropped `public` and rebuilt it as the owner,
    # which takes the application role's grants with it (tests/db_roles.py, `restore`). This
    # test runs the sweep as that role, so it puts them back first, as every test that runs as
    # the application role after one of those must. Without it, the test passed or failed on
    # which tests xdist happened to schedule before it on the same worker.
    await TestDatabaseRoles.from_environ(os.environ).restore(
        _test_dsn(), BootstrapSupport.migrations_dir()
    )
    app_dsn = os.environ.get("VIBEY_TEST_APP_DATABASE_URL", _test_dsn())
    preflight = ClusterPreflight(
        engine_auth=EngineAuthCheck(which=_every_binary),
        database_security=DatabaseSecurityChecks(probe=_Refused()),
    )
    checks = await preflight.run(
        dsn=app_dsn,
        workspace=tmp_path,
        migrations_dir=BootstrapSupport.migrations_dir(),
        environ={},
        uid=10001,
    )
    assert ClusterPreflight.all_ok(checks), [c for c in checks if not c.ok]
    assert {c.name for c in checks} == {
        "dsn-host",
        "non-root",
        "workspace-writable",
        "engine-auth",
        "database",
        "migrations",
        "ledger-guard",
        "local-auth",
    }


async def test_preflight_skips_the_migration_check_when_the_database_is_unreachable(
    tmp_path: Path,
) -> None:
    """No connection means no migration verdict -- reporting one anyway
    would be inventing a fact about a database nobody reached."""
    server = InMemoryPostgresServer(reachable=False)
    preflight = ClusterPreflight(
        engine_auth=EngineAuthCheck(which=_no_binary), connector=server.connector()
    )
    checks = await preflight.run(
        dsn=_PROBE_DSN,
        workspace=tmp_path,
        migrations_dir=BootstrapSupport.migrations_dir(),
        environ={},
        uid=10001,
    )
    assert not ClusterPreflight.all_ok(checks)
    assert "migrations" not in {c.name for c in checks}


class _PassingDatabaseSecurity:
    """The ledger-guard and local-auth checks read pg_catalog; the probe server does not
    answer those, so the sweep is given a double that reports both as passing."""

    async def run(self, conn: object, dsn: str) -> tuple[ClusterCheck, ...]:
        return (
            ClusterCheck("ledger-guard", True, "in force"),
            ClusterCheck("local-auth", True, "ok"),
        )


async def test_full_preflight_against_the_probe_server(tmp_path: Path) -> None:
    versions = {m.version for m in Migrator.discover_migrations(BootstrapSupport.migrations_dir())}
    server = InMemoryPostgresServer(applied=versions)
    preflight = ClusterPreflight(
        engine_auth=EngineAuthCheck(which=_every_binary),
        database_security=_PassingDatabaseSecurity(),
        connector=server.connector(),
    )
    checks = await preflight.run(
        dsn=_PROBE_DSN,
        workspace=tmp_path,
        migrations_dir=BootstrapSupport.migrations_dir(),
        environ={},
        uid=10001,
    )
    assert ClusterPreflight.all_ok(checks), [c for c in checks if not c.ok]
    assert [c.name for c in checks] == [
        "dsn-host",
        "non-root",
        "workspace-writable",
        "engine-auth",
        "database",
        "migrations",
        "ledger-guard",
        "local-auth",
    ]
    assert server.connections[0].closed is True


def test_all_ok_is_false_when_any_check_failed() -> None:
    assert ClusterPreflight.all_ok([ClusterCheck("a", True), ClusterCheck("b", True)])
    assert not ClusterPreflight.all_ok([ClusterCheck("a", True), ClusterCheck("b", False)])


def test_the_preflight_reads_paidloop_in_the_allow_list_as_claudeloop_alone() -> None:
    check = EngineAuthCheck.for_worker(engines="paidloop", provider=None, which=_every_binary)

    assert check.check({"ANTHROPIC_API_KEY": "x"}) == EngineAuthCheck.for_worker(
        engines="claudeloop", provider=None, which=_every_binary
    ).check({"ANTHROPIC_API_KEY": "x"})
