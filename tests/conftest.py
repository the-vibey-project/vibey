# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Root test configuration — per-worker database via PostgreSQL template pattern.

A session that selected an ``integration`` test creates ``vibey_test_template`` (migrated once, reused across
sessions; ``VIBEY_TEST_TEMPLATE_DB`` renames it) and clones it into
``vibey_test_<worker_id>`` for this process.
``VIBEY_TEST_DATABASE_URL`` is repointed so every downstream fixture and test
helper picks up the isolated per-worker database transparently.

The application connects as a restricted role, as a split production install does
(ADR-0055): ``VIBEY_PG_URL`` names ``vibey_test_app`` (``VIBEY_TEST_APP_ROLE``
renames it; an empty value falls back to one role for everything), which holds only
the declared grants. ``VIBEY_PG_MIGRATE_URL`` is never exported. So the whole suite
runs every application path under the grants production runs it under, and a query
that needs a privilege nobody declared fails here, as ``permission denied``.
``VIBEY_TEST_DATABASE_URL`` stays the owner's, for fixtures that set up or inspect
state the application itself never touches.
"""

import asyncio
import contextlib
import faulthandler
import os
import signal
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import asyncpg
import pytest
from hypothesis import HealthCheck, settings

from tests.db_reaper import BackgroundReap, HoldMark, TestDatabaseHold, TestDatabaseReaper
from tests.db_roles import TestDatabaseRoles
from tests.fakes.hub_lock import HubLockHolder
from tests.fakes.local_stack import FakeLocalStackFactory
from tests.support.base_dsn import BaseDsn
from tests.support.git_environment import InheritedGitEnvironment
from tests.support.isolation import OutsideServiceGuard
from tests.support.server_dsn import ServerDsn
from tests.support.shard_selection import ShardSelection
from tests.support.structlog_isolation import restored_structlog
from vibey.infrastructure.engine.repositories.migration_catalog import MigrationCatalog
from vibey.infrastructure.engine.repositories.migrator import Migrator

# The no-loss lane: `pytest -m noloss --hypothesis-profile=noloss`, the CI job "No-loss
# property suite (10,000 examples)". 10,000 is the definition of done in
# docs/plans/implementation-plan.md, and tests/domain/test_noloss_reference.py (protected)
# pins these values, so lowering them here fails that module instead of shrinking the
# suite. No deadline and no too_slow check: one example builds and gates a ledger of up to
# thirty events, and a slow CI runner is not a property failure. Loaded only when asked
# for -- every other run keeps Hypothesis' default profile. Never shadow it with a per-test
# `@settings(max_examples=...)`, which would override the profile for that test.
settings.register_profile(
    "noloss",
    max_examples=10_000,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
    print_blob=True,
)

# Every other run: Hypothesis' default example count, but no per-example deadline and no
# too_slow check, for the same reason as the no-loss lane -- a loaded machine is not a
# property failure. Under parallel suites (load average 60+) a 22 ms example took 253 ms
# and failed `test_every_dollar_the_budget_brake_sees_is_charged_somewhere` as "flaky"
# (2026-09-24). A test that genuinely needs a time bound declares it with @settings.
# `print_blob=True` in both profiles prints a `@reproduce_failure` line with a failing example,
# and CI uploads `.hypothesis/` when `gates` or `noloss` fails.
settings.register_profile(
    "vibey",
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
    print_blob=True,
)
settings.load_profile("vibey")

_MIGRATIONS_DIR = MigrationCatalog.packaged().directory
# The template is migrated from THIS checkout's migrations and then reused by
# every later session on the same server. Two checkouts whose migrations
# differ -- parallel worktrees, one carrying a migration the other lacks --
# would otherwise leak schema into each other's clones. Name it per checkout
# with VIBEY_TEST_TEMPLATE_DB; the default is the name it has always had.
_TEMPLATE_DB = os.environ.get("VIBEY_TEST_TEMPLATE_DB", "vibey_test_template")
_ROLES = TestDatabaseRoles.from_environ(os.environ)
# The `pg-embedded` extra's data directory (#467), gitignored and kept between sessions.
_EMBEDDED_DATA = Path(__file__).resolve().parents[1] / ".pytest_pg"


class WorkerDatabase:
    """This process's own database: built only when a selected test needs one (#400)."""

    def __init__(self) -> None:
        self._base_dsn: str | None = None
        # The hold on the database (tests/db_reaper.py): taken before the database exists,
        # released after it is dropped. A killed session's hold ends with its connection,
        # which is how the reaper tells a leaked database from one in use. The database's mark
        # names this process too, so a hold that ends while the process lives gives nothing away.
        self._hold: TestDatabaseHold | None = None
        # The reap of other, dead sessions' databases, run beside this session.
        self._reap: BackgroundReap | None = None
        # Drawn once per process, so setup and teardown name the same database; the
        # pid says whose it was if a crashed run leaves it behind.
        self._local_run_id = f"{os.getpid()}_{os.urandom(4).hex()}"

    @staticmethod
    def base_dsn_resolver() -> BaseDsn:
        return BaseDsn(os.environ, _EMBEDDED_DATA)

    @classmethod
    def admin_dsn_without_starting_a_server(cls) -> str:
        """The maintenance database of the server already named. With only the embedded one
        asked for, nothing is started for it here: the local default stands in."""
        resolver = cls.base_dsn_resolver()
        dsn = resolver.default() if resolver.starts_embedded else resolver.resolve().dsn
        return ServerDsn.with_database(dsn, "postgres")

    def setup(self) -> None:
        """Clone this process's database and point the environment at it."""
        resolved = self.base_dsn_resolver().resolve()
        base_dsn = resolved.dsn
        self._base_dsn = base_dsn
        # Once per session (a serial run, or the first xdist worker -- the controller collects
        # nothing, so it never gets here), clear what killed sessions left on this server. In
        # the background, so no run waits for it; VIBEY_TEST_REAP=0 turns it off and
        # VIBEY_TEST_REAP_LIMIT caps one session's drops.
        first = os.environ.get("PYTEST_XDIST_WORKER", "gw0") == "gw0"
        if first:
            # Which server was chosen (10.f); the DSN itself may hold a password.
            print(f"test database server: {resolved.source}", file=sys.stderr)
        if first and os.environ.get("VIBEY_TEST_REAP", "1") != "0":
            self._reap = BackgroundReap(
                TestDatabaseReaper(base_dsn),
                limit=int(os.environ.get("VIBEY_TEST_REAP_LIMIT", "200")),
            )
            self._reap.start()
        worker_dsn = asyncio.run(self._setup(base_dsn))
        os.environ["VIBEY_TEST_DATABASE_URL"] = worker_dsn
        # Some integration tests exercise the application entry point directly, whose
        # production settings are VIBEY_PG_URL (the application role) and
        # VIBEY_PG_MIGRATE_URL (the owner). Point both at this process's isolated database
        # so those tests cannot fall through to an unset configuration or a shared one.
        # The owner's DSN is never exported: only `vibey migrate` reads VIBEY_PG_MIGRATE_URL,
        # and the tests that run it set it for that one call.
        app_dsn = _ROLES.app_dsn(worker_dsn)
        os.environ["VIBEY_TEST_APP_DATABASE_URL"] = app_dsn
        os.environ["VIBEY_PG_URL"] = app_dsn

    def teardown(self) -> None:
        """Drop the database if one was built, and report what the reaper did."""
        if self._base_dsn is not None:
            with contextlib.suppress(Exception):
                asyncio.run(self._teardown(self._base_dsn))
        if self._reap is not None:
            report = self._reap.finish()
            if report is not None and (report.dropped or report.errors):
                print(report.line(), file=sys.stderr)

    def _worker_db_name(self) -> str:
        # xdist hands each worker a per-run id. A serial (-n 0) run gets none, and the old
        # fixed fallback named every such process, in every checkout on the server,
        # vibey_test_main_main -- which each run's startup terminated and dropped from under
        # whichever run was using it.
        worker = os.environ.get("PYTEST_XDIST_WORKER", "main")
        run_id = os.environ.get("PYTEST_XDIST_TESTRUNUID") or self._local_run_id
        return f"vibey_test_{worker}_{run_id}"

    async def _setup(self, base_dsn: str) -> str:
        """Create template (if needed) and per-worker clone; return worker DSN."""
        admin_dsn = ServerDsn.with_database(base_dsn, "postgres")
        wdb = self._worker_db_name()

        conn = await asyncpg.connect(admin_dsn)
        try:
            # Serialise template creation + clone so no process connects to the
            # template while another clones from it.
            await conn.execute("SELECT pg_advisory_lock(hashtext($1))", _TEMPLATE_DB)
            try:
                exists = await conn.fetchval(
                    "SELECT 1 FROM pg_database WHERE datname = $1",
                    _TEMPLATE_DB,
                )
                if not exists:
                    await conn.execute(f'CREATE DATABASE "{_TEMPLATE_DB}"')

                template_dsn = ServerDsn.with_database(base_dsn, _TEMPLATE_DB)
                migrations = Migrator.discover_migrations(_MIGRATIONS_DIR)
                await Migrator.apply_migrations(template_dsn, migrations)
                tmpl_conn = await asyncpg.connect(template_dsn)
                try:
                    # Roles are cluster-wide; grants live in the database, so the clone
                    # below inherits them from the template.
                    await _ROLES.ensure(conn)
                    await _ROLES.grant(tmpl_conn)
                finally:
                    await tmpl_conn.close()

                # The hold comes first, so this database never exists unheld while its session
                # is alive. The mark names this process and machine, so a hold that ends while the
                # process lives still gives nothing away: the reaper keeps the database until the
                # process is gone.
                mark = (
                    HoldMark.this_process().text()
                )  # before anything exists, so it cannot fail after
                self._hold = TestDatabaseHold(base_dsn, wdb)
                self._hold.start()
                # Drop-if-exists handles crashed prior runs (AC-14).
                await conn.execute(
                    "SELECT pg_terminate_backend(pid) "
                    "FROM pg_stat_activity "
                    "WHERE datname = $1 AND pid <> pg_backend_pid()",
                    wdb,
                )
                await conn.execute(f'DROP DATABASE IF EXISTS "{wdb}"')
                await conn.execute(
                    f'CREATE DATABASE "{wdb}" TEMPLATE "{_TEMPLATE_DB}"',
                )
                await conn.execute(f"COMMENT ON DATABASE \"{wdb}\" IS '{mark}'")
            finally:
                await conn.execute(
                    "SELECT pg_advisory_unlock(hashtext($1))",
                    _TEMPLATE_DB,
                )
        finally:
            await conn.close()

        return ServerDsn.with_database(base_dsn, wdb)

    async def _teardown(self, base_dsn: str) -> None:
        wdb = self._worker_db_name()
        admin_dsn = ServerDsn.with_database(base_dsn, "postgres")
        conn = await asyncpg.connect(admin_dsn)
        try:
            await conn.execute(
                "SELECT pg_terminate_backend(pid) "
                "FROM pg_stat_activity "
                "WHERE datname = $1 AND pid <> pg_backend_pid()",
                wdb,
            )
            await conn.execute(f'DROP DATABASE IF EXISTS "{wdb}"')
        finally:
            await conn.close()
            if self._hold is not None:
                self._hold.release()


WORKER_DATABASE = WorkerDatabase()


# Where SIGUSR1 sends this process's stacks. Kept open for the life of the process: the
# handler writes to the descriptor, and a closed one would dump nothing.
_STACKS_FILE: object = None


# Module-level rather than a class (ADR-0016's written reason): pytest resolves hooks by
# name at conftest scope, and this is called from one and by one meta test.
def _arm_stack_dump() -> None:
    """On SIGUSR1, dump every thread's stack, and keep running.

    The storm's push-gate reaper sends it to a hung suite before it kills the suite, so the
    kill leaves a record of what was stuck (tests/meta/test_a_hung_test_names_itself.py).
    With `VIBEY_PYTEST_STACKS_DIR` set -- `push_gate.py run` sets it -- the dump goes to one
    file per process there, because a worker's stderr is captured by pre-commit, which the
    reaper is about to kill with it. Without it, to stderr.
    """
    global _STACKS_FILE
    where = os.environ.get("VIBEY_PYTEST_STACKS_DIR")
    if where:
        Path(where).mkdir(parents=True, exist_ok=True)
        _STACKS_FILE = open(  # noqa: SIM115 - must outlive this call; see _STACKS_FILE
            Path(where) / f"pytest-{os.getpid()}.stacks", "a", encoding="utf-8"
        )
        faulthandler.register(signal.SIGUSR1, file=_STACKS_FILE, all_threads=True)
    else:
        faulthandler.register(signal.SIGUSR1, all_threads=True)


# How many xdist workers the suite may start: the cores, bounded by the database's connections.
#
# `-n auto` is one worker per core, and every worker owns a database cloned from the template and
# connects to it. The old answer was a flat `--maxprocesses=8` in addopts: safe, and a cap that left
# cores idle on any larger machine (a 10-core laptop ran 8). The real bound is the server's
# free connections (`max_connections` less what other sessions hold now), so that is what is
# read: each worker is budgeted CONNECTIONS_PER_WORKER connections (a worker was seen holding two to five open at once on 2026-12-19; the budget is a
# deliberate multiple of that, not a measured peak), RESERVE are left for everyone else on the
# server (other sessions, the reaper, an admin), and the rest divides into workers. At the default
# `max_connections = 100` and an idle server that is 11 workers; on a server tuned higher it is the core count. When
# the server cannot be asked, the old cap applies: fail toward fewer workers, never more.


class XdistWorkerBudget:
    """The worker count the suite may use against one database server."""

    CONNECTIONS_PER_WORKER = 8
    RESERVE = 10
    FALLBACK_CAP = 8

    def __init__(self, admin_dsn: str, cores: int) -> None:
        self._dsn = admin_dsn
        self._cores = max(1, cores)

    def limit(self) -> int:
        try:
            free = asyncio.run(self._free_connections())
        except Exception:  # an unreachable or unreadable server is the fallback, not an error
            return min(self._cores, self.FALLBACK_CAP)
        return self.bound(free, self._cores)

    @classmethod
    def bound(cls, free_connections: int, cores: int) -> int:
        """At least one worker, at most one per core, and never more than the connections allow."""
        affordable = (free_connections - cls.RESERVE) // cls.CONNECTIONS_PER_WORKER
        return max(1, min(max(1, cores), affordable))

    async def _free_connections(self) -> int:
        """The server's limit less what every other session holds right now.

        The server is shared (other worktrees, other agents run suites against it), so the limit
        alone is not a budget: a push measured on 2026-12-19 failed 117 tests at setup with
        `too many clients` when eleven workers were started against a server another session had
        already filled to 83 of 100.
        """
        connection = await asyncpg.connect(self._dsn, timeout=5)
        try:
            limit = int(await connection.fetchval("SHOW max_connections"))
            in_use = int(await connection.fetchval("SELECT count(*) FROM pg_stat_activity"))
            return limit - in_use
        finally:
            await connection.close()


OUTSIDE_SERVICE_GUARD = OutsideServiceGuard.from_pyproject()


def pytest_xdist_auto_num_workers(config: pytest.Config) -> int:
    """`-n auto`: one worker per core (xdist's own count), bounded by what the database server
    can connect (`XdistWorkerBudget`, above). Replaces the flat `--maxprocesses=8` addopts cap."""
    from xdist.plugin import pytest_xdist_auto_num_workers as cores

    admin = WorkerDatabase.admin_dsn_without_starting_a_server()
    return XdistWorkerBudget(admin, cores(config)).limit()


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """`VIBEY_SHARD=<i>/<n>` keeps one shard of the run, after `-m` has deselected."""
    ShardSelection.take(os.environ).apply(items, config.hook)


def pytest_configure(config: pytest.Config) -> None:
    OUTSIDE_SERVICE_GUARD.install()
    config.addinivalue_line(
        "markers",
        "real_acp_user_config: runs the real BootstrapSupport.acp_user_config, not the hermetic one",
    )
    # Before any test module is imported, so that nothing this process starts, or snapshots, can
    # reach the repository whose hook started the suite (tests/support/git_environment.py).
    InheritedGitEnvironment(os.environ).remove()
    # Early, so a hang in the database setup is as legible as one in a test.
    _arm_stack_dump()
    # Typer reads this once, when typer.rich_utils is first imported, and a CliRunner(env=...)
    # sets it only for the length of one call. Whichever test in a worker rendered help or an
    # error first therefore decided, for every later test in that worker, whether CI's
    # GITHUB_ACTIONS forced ANSI codes into option names ("-" and "-json" as two styled spans)
    # and broke plain substring checks on --help. Set it for the whole process instead, in
    # every worker, before any test can import it.
    os.environ.setdefault("_TYPER_FORCE_DISABLE_TERMINAL", "1")
    # Nothing is connected here (#400). The base DSN is recorded for the workers this process
    # starts, and no ambient application DSN survives: a run that builds no database must not
    # leave a test pointed at the developer's own.
    # An embedded server is started only by the processes that selected an integration test,
    # so nothing is recorded for it here: each worker attaches to the one data directory.
    resolver = WorkerDatabase.base_dsn_resolver()
    if not resolver.starts_embedded:
        os.environ["_VIBEY_TEST_BASE_DSN"] = resolver.resolve().dsn
    os.environ.pop("VIBEY_PG_URL", None)
    os.environ.pop("VIBEY_PG_MIGRATE_URL", None)
    # The historical suite keeps in-process surfaces and needs no broker: `queue` is the default
    # transport (ADR-0047 section 15), and the lanes' own suites choose it explicitly.
    os.environ.setdefault("VIBEY_SURFACES_TRANSPORT", "direct")


# Module-level: pytest resolves conftest hooks by name at module scope (as
# src/vibey_tools/gh/test/conftest.py:32-33 says).
def pytest_collection_finish(session: pytest.Session) -> None:
    if any(item.get_closest_marker("integration") is not None for item in session.items):
        WORKER_DATABASE.setup()


@pytest.fixture
def hub_lock() -> Iterator[HubLockHolder]:
    """The hub's lock held by this test as a running hub holds it (`tests/fakes/hub_lock.py`),
    so a runtime record written through it names a live hub; every lock is let go after."""
    holder = HubLockHolder()
    try:
        yield holder
    finally:
        holder.close()


class _WeekdayIndependentSabbath:
    """A host Sabbath gate that never holds and whose location is resolved, so no test's
    outcome depends on the weekday or the machine it runs on (8.i, ADR-0070). Tests of the
    Sabbath itself opt out with `@pytest.mark.sabbath` and name their own instant."""

    def hold(self) -> None:
        return None

    def describe(self) -> list[str]:
        return ["sabbath: enabled (test stub)"]

    def location_resolved(self) -> bool:
        return True


@pytest.fixture(autouse=True)
def _outside_service_guard(request: pytest.FixtureRequest) -> Iterator[None]:
    """A test without the `integration` or `paid` marker may not reach an outside service
    (#402): the attempt itself fails, naming the test and the target."""
    node = request.node
    if node.get_closest_marker("integration") or node.get_closest_marker("paid"):
        yield
        return
    with OUTSIDE_SERVICE_GUARD.armed(node.nodeid):
        yield


@pytest.fixture(autouse=True)
def _weekday_independent_sabbath(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    if request.node.get_closest_marker("sabbath") is None:
        from vibey.cli.engine.services.sabbath import Sabbath

        monkeypatch.setattr(Sabbath.sabbath(), "_factory", _WeekdayIndependentSabbath)


@pytest.fixture(autouse=True)
def _hermetic_supervisor(
    monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """`vibey doctor` asks whether the supervised services run (#1189). Every test sees a
    host with none installed, so no outcome depends on the machine's own units and no
    test asks its real service manager. The supervisor's own tests build their own."""
    from vibey.cli.engine.services.supervisor_command import SupervisorCommand
    from vibey.infrastructure.engine.services.supervisor_host import SupervisorHost

    home = tmp_path_factory.getbasetemp() / "unsupervised-home"

    def unsupervised(platform: str) -> SupervisorHost:
        return SupervisorHost(
            platform, home=home, environ={}, uid=0, run=lambda argv: (1, "not asked")
        )

    monkeypatch.setattr(SupervisorCommand.supervisor(), "_host_factory", unsupervised)


@pytest.fixture(autouse=True)
def _hermetic_host_health(
    monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """`vibey doctor` reads the machine's weekly host-health record. Every test sees a host
    with none, so no outcome depends on this machine's own record or the checkout's
    committed one. The section's own tests build their own."""
    from vibey.cli.engine.services.host_health_doctor import HostHealthDoctor

    empty = tmp_path_factory.getbasetemp() / "no-host-health"
    empty.mkdir(exist_ok=True)
    monkeypatch.setattr(HostHealthDoctor.host_health(), "_home", empty)
    monkeypatch.setattr(HostHealthDoctor.host_health(), "_root", empty)


@pytest.fixture(autouse=True)
def _hermetic_local_stack() -> Iterator[None]:
    """`vibey doctor` asks what this host's local stack holds (#686). Every test sees a host
    that is no default OS, so no package manager, service manager or Ollama is asked."""
    from vibey.cli.engine.services.cli_composition import CliComposition

    with CliComposition.default_local_stack(FakeLocalStackFactory(None, label="a test host")):
        yield


@pytest.fixture(autouse=True)
def _hermetic_claude_config(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """`vibey doctor` runs the real `claudeloop doctor`, which asks the Claude Code CLI for
    `mcp list`, and that health-checks every MCP server the developer's own account has
    configured (50 s on a machine with 118 of them, 0.5 s with none). No test may depend on
    that: every test sees a Claude Code config folder with no servers and no login, so the
    answer and its cost no longer depend on whose machine runs it. A test that needs the real
    CLI against the real account is marked `live` or `paid` and keeps the ambient folder."""
    if request.node.get_closest_marker("live") or request.node.get_closest_marker("paid"):
        return
    if "/tests/live/" in str(request.node.fspath):
        return
    empty = tmp_path_factory.getbasetemp() / "claude-config-empty"
    empty.mkdir(exist_ok=True)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(empty))


@pytest.fixture(autouse=True)
def _hermetic_web_search(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Web search is local-first: with nothing set, vibey asks a SearXNG on loopback, and with a
    Brave key it falls back to Brave. No test may reach either for real, nor read a real key
    from the developer's own environment. So every test starts with none of the search settings
    set, every connection the search opener would make is refused (SearXNG is down, and so is
    Brave), and the once-per-process Brave notice is fresh. A test that injects its own opener
    is unaffected; one marked `web_network` runs the real opener against its own loopback
    server."""
    from vibey.infrastructure.engine.services.backup_notice import BackupNotice
    from vibey.infrastructure.engine.services.guarded_opener import GuardedOpener
    from vibey.infrastructure.engine.services.search import Search

    for name in (
        *Search.BRAVE_KEY_NAMES,
        "BRAVE_SEARCH_API_KEY",
        "VIBEY_SEARXNG_URL",
        "WEBSEARCH_SEARXNG_URL",
        "VIBEY_SEARCH_PROVIDER",
        "WEBSEARCH_PROVIDER",
        "VIBEY_SEARCH_TIMEOUT",
        "WEBSEARCH_TIMEOUT",
        "VIBEY_SEARCH_RESULTS",
        "WEBSEARCH_RESULTS",
        "VIBEY_SEARXNG_INSTANCE",
        "WEBSEARCH_SEARXNG_INSTANCE",
        "VIBEY_SEARCH_IDENTITY_TTL",
        "WEBSEARCH_IDENTITY_TTL",
        # An engine session's names (SP-LOOPS Phase 6): a test run inside a session must not
        # send `vibey search` to that session's hub, nor be refused for want of one.
        "VIBEY_HUB_URL",
        "VIBEY_WEB_TOKEN_FILE",
        "VIBEY_WEB_STATE",
        "WEBSEARCH_COMMAND",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(BackupNotice.process_backup_notice(), "_said", False)
    from vibey.infrastructure.engine.services.searxng_backend import SearxngBackend

    monkeypatch.setattr(SearxngBackend, "_verified", {})
    # Nor may a test find the developer's own provisioned SearXNG (ADR-0102): the person's
    # record is looked for in a folder that does not exist.
    from vibey.infrastructure.engine.services.searxng_files import SearxngFiles

    nowhere = SearxngFiles(Path("/nonexistent-vibey-hermetic-test") / "searxng")
    monkeypatch.setattr(SearxngFiles, "personal", classmethod(lambda cls, folder=None: nowhere))
    # Nor may the hub's `[web]` settings come from the developer's own vibey.toml (ADR-0102).
    from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
    from vibey.cli.engine.services.hub_pair import HubPair
    from vibey.cli.engine.services.web_tools_doctor import WebToolsDoctor
    from vibey.infrastructure.engine.services.hub_gateway import HubGateway

    if request.node.get_closest_marker("real_acp_user_config") is None:
        monkeypatch.setattr(
            BootstrapSupport,
            "acp_user_config",
            lambda: Path("/nonexistent-vibey-hermetic-test") / "vibey.toml",
        )
    # Nor may doctor's `web-tools` line read the developer's own `[web]`, or ask a hub that may
    # be running on this computer: it is told none answers.

    def no_hub(url: str, cafile: object) -> bytes:
        raise ConnectionRefusedError("hermetic test: no hub is reachable")

    monkeypatch.setattr(WebToolsDoctor.web_tools_doctor(), "_probe", no_hub)
    # Nor may `vibey hub start | stop | status` read the developer's own `[hub]`, or so find
    # their hub's record and lock (Task 11a fix round).

    # Nor may `vibey hub pair | devices | revoke` read the developer's own `[hub]` (Task 11a).

    monkeypatch.setattr(
        HubPair,
        "own_config",
        lambda: Path("/nonexistent-vibey-hermetic-test") / "vibey.toml",
    )
    # Nor may `vibey loops marketplace | plugin | mcp | skills | snapshots` read or write the
    # developer's own `[loops]`, lock or store (SP-LOOPS Task 7): the person's file is looked
    # for in a folder that does not exist, so a write fails instead of landing there.

    # Nor may the MCP gateway read the developer's own `[hub]` or `[web]`.

    monkeypatch.setattr(
        HubGateway,
        "personal_config",
        lambda: Path("/nonexistent-vibey-hermetic-test") / "vibey.toml",
    )
    # Nor may `vibey fetch` or the DESIGN research read the developer's own `[web]` (Task 11a).
    from vibey.domain.engine.models.web_tool_settings import WebToolSettings
    from vibey.infrastructure.engine.services.page_fetcher import PageFetcher

    monkeypatch.setattr(PageFetcher, "own_web_settings", WebToolSettings)
    # And no fetch the hub makes may resolve a real name: a test injects its own resolver.
    from vibey.infrastructure.engine.services.guarded_page_fetch import GuardedPageFetch

    if request.node.get_closest_marker("web_network") is None:
        monkeypatch.setattr(
            GuardedPageFetch,
            "system_addresses",
            staticmethod(lambda host, port: []),
        )
    if request.node.get_closest_marker("web_network") is None:

        def refused(self: GuardedOpener, request: object, timeout: float) -> object:
            raise ConnectionRefusedError("hermetic test: no search backend is reachable")

        monkeypatch.setattr(GuardedOpener, "__call__", refused)


@pytest.fixture(autouse=True)
def _hermetic_loop_capabilities(
    monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """A BUILD run for claudeloop is given the person's locked capability snapshot (SP-LOOPS
    Phase 4), resolved from their own `[loops]`, lock and store, and a worker sweeps that store
    as it starts. No test may read or write the developer's: every service the worker composes
    uses a person whose `vibey.toml` is in pytest's own folder (absent, so the default bundle),
    with the store beside it. A test that passes `user_config` keeps it; one that tests the
    composition's own default imports the function by name before this wraps it."""
    from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport

    person = tmp_path_factory.getbasetemp() / "loops-person" / "vibey.toml"
    real = BootstrapSupport.loop_capabilities_service

    def hermetic(run_deadline: Any = None, *, user_config: Path | None = None) -> Any:
        return real(run_deadline, user_config=user_config if user_config is not None else person)

    monkeypatch.setattr(BootstrapSupport, "loop_capabilities_service", hermetic)
    # Nor may a BUILD run find the developer's own running hub, or mint a session into its
    # registry (SP-LOOPS Phase 6): the hub's state folder is one in pytest's own folder, where no
    # hub has ever run, so every run is told it has no web. A test that passes `state_dir` keeps it.
    real_web = BootstrapSupport.run_web_grants
    hub_state = tmp_path_factory.getbasetemp() / "loops-person" / "hub-state"

    def hermetic_web(run_deadline: Any, *, state_dir: Path | None = None) -> Any:
        return real_web(run_deadline, state_dir=state_dir if state_dir is not None else hub_state)

    monkeypatch.setattr(BootstrapSupport, "run_web_grants", hermetic_web)
    # Nor may a worker's start-up sweep remove anything from the developer's registry (Task 7).
    real_sweep = BootstrapSupport.session_registry_sweep

    def hermetic_sweep(*, state_dir: Path | None = None) -> Any:
        return real_sweep(state_dir=state_dir if state_dir is not None else hub_state)

    monkeypatch.setattr(BootstrapSupport, "session_registry_sweep", hermetic_sweep)


@pytest.fixture(autouse=True)
def _structlog_is_restored() -> Iterator[None]:
    """No test's logging configuration outlives it (`tests/support/structlog_isolation.py`)."""
    with restored_structlog():
        yield


_RUNTIMES = frozenset({"docker", "podman"})


@pytest.fixture(autouse=True)
def _no_container_runtime(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test may run a real container runtime (ADR-0102): unless the opt-in
    `VIBEY_TEST_SEARXNG_CONTAINER=1` is set, vibey finds no runtime in its trusted folders, nothing
    listens on SearXNG's port, and any exec or subprocess of `docker` or `podman` fails loudly
    instead of running. A test that drives the lookup or the probe injects its own folders or
    seam."""
    if os.environ.get("VIBEY_TEST_SEARXNG_CONTAINER") == "1":
        return
    import subprocess

    from vibey.infrastructure.engine.services.container_runtime import ContainerRuntime
    from vibey.infrastructure.engine.services.searxng_provisioner import SearxngProvisioner

    monkeypatch.setattr(ContainerRuntime, "_lookup", lambda self: None)
    monkeypatch.setattr(SearxngProvisioner, "_connects", staticmethod(lambda port: False))

    def refuse(program: object) -> None:
        if Path(str(program)).name in _RUNTIMES:
            raise AssertionError(f"a test tried to run a real container runtime: {program}")

    real_execve = os.execve

    def guarded_execve(path: Any, argv: Any, env: Any) -> None:
        refuse(path)
        real_execve(path, argv, env)

    monkeypatch.setattr(os, "execve", guarded_execve)
    real_child = subprocess.Popen._execute_child  # type: ignore[attr-defined]

    def guarded_child(self: Any, args: Any, executable: Any, *rest: Any, **kw: Any) -> Any:
        first = args if isinstance(args, (str, bytes, os.PathLike)) else next(iter(args), "")
        refuse(executable or first)
        return real_child(self, args, executable, *rest, **kw)

    monkeypatch.setattr(subprocess.Popen, "_execute_child", guarded_child)


def pytest_unconfigure(config: pytest.Config) -> None:
    WORKER_DATABASE.teardown()
