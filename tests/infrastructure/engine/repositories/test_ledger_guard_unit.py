# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ledger guard's inspector, reconciler and migration entry points over a scripted
connection, with no server (#443)."""

from typing import Any

import asyncpg
import pytest
from sqlalchemy import column, delete, select, table, update

from tests.fakes.scripted_asyncpg import ScriptedPostgres
from vibey.infrastructure.engine.models.app_role_missing import AppRoleMissing
from vibey.infrastructure.engine.models.append_only_violation import AppendOnlyViolation
from vibey.infrastructure.engine.models.database_endpoints import DatabaseEndpoints
from vibey.infrastructure.engine.models.owner_cannot_create_role import OwnerCannotCreateRole
from vibey.infrastructure.engine.models.role_separation_refused import RoleSeparationRefused
from vibey.infrastructure.engine.models.schema_not_migrated import SchemaNotMigrated
from vibey.infrastructure.engine.repositories.app_role_grants import AppRoleGrants
from vibey.infrastructure.engine.repositories.append_only_guard import AppendOnlyGuard
from vibey.infrastructure.engine.repositories.database_role_reconciler import (
    DatabaseRoleReconciler,
)
from vibey.infrastructure.engine.repositories.ledger_guard import LedgerGuard
from vibey.infrastructure.engine.repositories.ledger_guard_inspector import LedgerGuardInspector
from vibey.infrastructure.engine.repositories.ledger_guard_status import LedgerGuardStatus
from vibey.infrastructure.engine.repositories.owner_migration import OwnerMigration
from vibey.infrastructure.engine.repositories.role_identifier import RoleIdentifier
from vibey.infrastructure.engine.repositories.schema_preparer import SchemaPreparer

VERSION = "SHOW server_version_num"


def _role_row(**overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "role": "app",
        "owner": "owner",
        "superuser": False,
        "owns": False,
        "create_in_public": False,
        "create_in_database": False,
        "refuse_sha256": LedgerGuard.REFUSE_REWRITE_SHA256,
    }
    return {**row, **overrides}


def _trigger(name: str, **overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "tgname": name,
        "tgenabled": "O",
        "function": LedgerGuard.REFUSE_REWRITE,
        "tgtype": LedgerGuard.EXPECTED_TGTYPE[name],
    }
    return {**row, **overrides}


def _inspected(
    *,
    role: dict[str, Any],
    owned: list[dict[str, str]] | None = None,
    definers: list[dict[str, str]] | None = None,
    parts: list[str] | None = None,
    triggers: dict[str, list[dict[str, Any]]] | None = None,
    version: str = "180000",
    may_set: bool = False,
    held: bool = False,
) -> ScriptedPostgres:
    found = triggers or {}
    return ScriptedPostgres(
        {
            LedgerGuard._ROLE: [role],
            VERSION: version,
            "has_parameter_privilege": may_set,
            LedgerGuard._OWNED: owned or [],
            LedgerGuard._DEFINERS: definers or [],
            LedgerGuard._PARTITIONS: [{"name": name} for name in parts or []],
            "has_table_privilege": held,
            LedgerGuard._TRIGGERS: lambda name: found.get(name, []),
        }
    )


async def test_a_guard_in_force_has_no_problem_to_report() -> None:
    both = [_trigger(LedgerGuard.ROW_GUARD_TRIGGER), _trigger(LedgerGuard.TRUNCATE_GUARD_TRIGGER)]
    conn = _inspected(
        role=_role_row(), parts=["public.event"], triggers={"public.event": both}, version="140000"
    )

    status = await LedgerGuardInspector().inspect(conn)  # type: ignore[arg-type]

    assert status == LedgerGuardStatus("app")
    assert LedgerGuard.SAFE_SEARCH_PATH in conn.executed


async def test_an_unmigrated_database_is_said_to_be() -> None:
    conn = _inspected(role=_role_row(owner=None))

    status = await LedgerGuardInspector().inspect(conn)  # type: ignore[arg-type]

    assert status.problems == ("the ledger table does not exist (unmigrated)",)


async def test_every_way_past_the_guard_is_named() -> None:
    owned = [{"name": f"t{n}", "kind": "table"} for n in range(LedgerGuard._OWNED_SHOWN + 2)]
    row_trigger = _trigger(
        LedgerGuard.ROW_GUARD_TRIGGER, tgenabled="R", function="public.other()", tgtype=0
    )
    conn = _inspected(
        role=_role_row(
            superuser=True,
            owns=True,
            create_in_public=True,
            create_in_database=True,
            refuse_sha256="edited",
        ),
        owned=owned,
        definers=[
            {"name": name, "runs_as": "owner"} for name in ("public.sneaky()", "public.allowed()")
        ],
        parts=["public.event_a", "public.event_b"],
        triggers={
            "public.event_a": [
                row_trigger,
                _trigger(LedgerGuard.TRUNCATE_GUARD_TRIGGER, tgenabled="D"),
            ]
        },
        may_set=True,
        held=True,
    )

    inspector = LedgerGuardInspector(frozenset({"public.allowed()"}))
    said = (await inspector.inspect(conn)).describe()  # type: ignore[arg-type]

    for expected in (
        "superuser",
        "owns the ledger",
        "CREATE in schema public",
        "CREATE schemas",
        "session_replication_role",
        "is not the function the migrations installed",
        "and 2 more",
        "SECURITY DEFINER public.sneaky()",
        "UPDATE, DELETE, TRUNCATE on public.event_a",
        "is not enabled for every session",
        "does not call",
        "does not fire",
        "is disabled on public.event_a",
        "public.event_b has no",
    ):
        assert expected in said
    assert "public.allowed()" not in said


async def test_a_short_list_of_owned_objects_is_shown_whole() -> None:
    conn = _inspected(role=_role_row(), owned=[{"name": "t", "kind": "table"}])

    status = await LedgerGuardInspector().inspect(conn)  # type: ignore[arg-type]

    assert status.problems == ("it owns t (table)",)


GRANTS = AppRoleGrants(
    tables={"event": ("SELECT", "INSERT")},
    sequences={"ids": ("USAGE",)},
    functions=("append_event",),
)


def _owner(**script: Any) -> ScriptedPostgres:
    base: dict[str, Any] = {
        "pg_catalog.format('CREATE ROLE": "CREATE ROLE app LOGIN",
        "current_database()": "vibey",
        VERSION: "180000",
        LedgerGuard._DEFAULT_ACL: [
            {"schema": "public", "grantor": "owner", "kind": "TABLES"},
            {"schema": None, "grantor": "owner", "kind": "SEQUENCES"},
        ],
        LedgerGuard._PARTITIONS: [{"name": "public.event_a"}],
        "pg_catalog.pg_proc": [{"sig": "public.append_event()"}],
    }
    base.update(script.pop("answers", {}))
    return ScriptedPostgres(base)


def _role(**flags: bool) -> dict[str, Any]:
    return {
        LedgerGuard._APP_ROLE: {"rolsuper": False, "rolcreaterole": False, "member": False} | flags
    }


def test_the_declared_grants_are_the_default() -> None:
    assert DatabaseRoleReconciler().grants is LedgerGuard.app_role_grants()
    assert DatabaseRoleReconciler(GRANTS).grants is GRANTS
    assert GRANTS.ledger_privileges() == ("SELECT", "INSERT")


async def test_closing_the_schema_revokes_create_from_public() -> None:
    owner = _owner()

    await DatabaseRoleReconciler(GRANTS).close_schema(owner)  # type: ignore[arg-type]

    assert owner.executed[-1] == "REVOKE CREATE ON SCHEMA public FROM PUBLIC"


async def test_a_missing_role_is_created_and_given_exactly_the_declared_grants() -> None:
    owner = _owner()

    await DatabaseRoleReconciler(GRANTS).reconcile(owner, app_role="app", app_password="pw")  # type: ignore[arg-type]

    said = "\n".join(owner.executed)
    assert "CREATE ROLE app LOGIN" in said
    assert 'GRANT SELECT, INSERT ON TABLE public."event" TO "app"' in said
    assert 'GRANT USAGE ON SEQUENCE public."ids" TO "app"' in said
    assert 'GRANT EXECUTE ON FUNCTION public.append_event() TO "app"' in said
    assert "REVOKE ALL ON TABLE public.event_a FROM PUBLIC" in said
    assert 'IN SCHEMA "public" REVOKE ALL ON TABLES' in said
    assert "REVOKE SET ON PARAMETER session_replication_role" in said


async def test_a_missing_role_needs_a_password() -> None:
    with pytest.raises(AppRoleMissing, match="app"):
        await DatabaseRoleReconciler(GRANTS).reconcile(_owner(), app_role="app")  # type: ignore[arg-type]


async def test_an_owner_that_may_not_create_roles_says_so() -> None:
    owner = ScriptedPostgres(
        {
            "SELECT pg_catalog.format": "CREATE ROLE app LOGIN",
            "CREATE ROLE app LOGIN": asyncpg.InsufficientPrivilegeError("no"),
        }
    )

    with pytest.raises(OwnerCannotCreateRole, match="app"):
        await DatabaseRoleReconciler(GRANTS).reconcile(owner, app_role="app", app_password="pw")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("flags", "why"),
    [
        ({"rolsuper": True}, "superuser"),
        ({"rolcreaterole": True}, "may create roles"),
        ({"member": True}, "member of"),
    ],
)
async def test_a_role_that_could_grant_itself_the_ledger_is_refused(
    flags: dict[str, bool], why: str
) -> None:
    owner = _owner(answers=_role(**flags))

    with pytest.raises(RoleSeparationRefused, match=why):
        await DatabaseRoleReconciler(GRANTS).reconcile(owner, app_role="app")  # type: ignore[arg-type]


async def test_before_postgresql_15_there_is_no_parameter_grant_to_revoke() -> None:
    owner = _owner(answers={**_role(), VERSION: "140000"})

    await DatabaseRoleReconciler(GRANTS).reconcile(owner, app_role="app")  # type: ignore[arg-type]

    assert not any("session_replication_role" in sql for sql in owner.executed)


async def test_an_owner_that_may_not_revoke_the_parameter_leaves_it_to_the_inspector() -> None:
    owner = _owner(answers=_role())
    owner.script = {
        "REVOKE SET ON PARAMETER": asyncpg.InsufficientPrivilegeError("no"),
        **owner.script,
    }

    await DatabaseRoleReconciler(GRANTS).reconcile(owner, app_role="app")  # type: ignore[arg-type]

    assert owner.executed[-1] == "SELECT public.ledger_guard_partitions()"


async def test_a_lost_catalogue_race_is_retried() -> None:
    outcomes: list[Any] = [asyncpg.InternalServerError("tuple concurrently updated"), None]
    owner = _owner(answers=_role())
    owner.script = {"REVOKE SET ON PARAMETER": lambda: outcomes.pop(0), **owner.script}

    await DatabaseRoleReconciler(GRANTS).reconcile(owner, app_role="app")  # type: ignore[arg-type]

    assert outcomes == []


async def test_any_other_server_error_is_raised() -> None:
    owner = _owner(answers=_role())
    owner.script = {
        "REVOKE SET ON PARAMETER": asyncpg.InternalServerError("disk on fire"),
        **owner.script,
    }

    with pytest.raises(asyncpg.InternalServerError, match="disk on fire"):
        await DatabaseRoleReconciler(GRANTS).reconcile(owner, app_role="app")  # type: ignore[arg-type]


class _Migrator:
    def __init__(self, *, may_migrate: bool, pending: tuple[str, ...] = ()) -> None:
        self._may, self._pending = may_migrate, pending
        self.applied: list[str] = []

    def connected(self, dsn: str) -> Any:
        return ScriptedPostgres().transaction()

    async def may_migrate(self, conn: object) -> bool:
        return self._may

    async def pending(self, conn: object, migrations: object) -> tuple[str, ...]:
        return self._pending

    async def apply_url(self, dsn: str, migrations: object, **_: object) -> tuple[str, ...]:
        self.applied.append(dsn)
        return ("0001",)


class _Inspector:
    async def inspect(self, conn: object) -> LedgerGuardStatus:
        return LedgerGuardStatus("app")


ENDPOINTS = DatabaseEndpoints("postgresql://a%40p:p%3Aw@db/vibey")


def test_the_dsn_names_the_application_role_and_its_password() -> None:
    assert (ENDPOINTS.app_role, ENDPOINTS.app_password) == ("a@p", "p:w")
    bare = DatabaseEndpoints("postgresql://db/vibey")
    assert (bare.app_role, bare.app_password) == (None, None)


@pytest.mark.parametrize("may_migrate", [True, False])
async def test_preparing_migrates_only_a_role_that_may(may_migrate: bool) -> None:
    migrator = _Migrator(may_migrate=may_migrate)
    preparer = SchemaPreparer(migrator=migrator, inspector=_Inspector())  # type: ignore[arg-type]

    status = await preparer.prepare(ScriptedPostgres(), ENDPOINTS, ())  # type: ignore[arg-type]

    assert status.in_force
    assert migrator.applied == ([ENDPOINTS.app_url] if may_migrate else [])


async def test_preparing_refuses_a_stale_schema() -> None:
    migrator = _Migrator(may_migrate=False, pending=("0009",))
    preparer = SchemaPreparer(migrator=migrator, inspector=_Inspector())  # type: ignore[arg-type]

    with pytest.raises(SchemaNotMigrated, match="0009"):
        await preparer.prepare(ScriptedPostgres(), ENDPOINTS, ())  # type: ignore[arg-type]


class _Reconciler:
    def __init__(self) -> None:
        self.reconciled: list[str] = []

    async def close_schema(self, owner: object) -> None:
        return None

    async def reconcile(self, owner: object, *, app_role: str, app_password: str | None) -> None:
        self.reconciled.append(app_role)


@pytest.mark.parametrize(
    ("app", "reconciled"),
    [
        (None, None),
        (ENDPOINTS, "a@p"),
        (DatabaseEndpoints("postgresql://owner@db/vibey"), None),
    ],
)
async def test_vibey_migrate_reconciles_a_separate_application_role(
    app: DatabaseEndpoints | None, reconciled: str | None
) -> None:
    opened: list[ScriptedPostgres] = []

    async def connect(dsn: str) -> ScriptedPostgres:
        opened.append(ScriptedPostgres({"current_user": "owner"}))
        return opened[-1]

    reconciler = _Reconciler()
    migration = OwnerMigration(
        migrator=_Migrator(may_migrate=True),  # type: ignore[arg-type]
        reconciler=reconciler,  # type: ignore[arg-type]
        inspector=_Inspector(),  # type: ignore[arg-type]
        connect=connect,
    )

    report = await migration.run(owner_url="postgresql://owner@db/vibey", app=app, migrations=())

    assert report.applied == ("0001",)
    assert report.reconciled_role == reconciled
    assert (report.guard is None) is (app is None)
    assert reconciler.reconciled == ([reconciled] if reconciled else [])
    assert all(conn.closed for conn in opened)


@pytest.mark.parametrize("name", ["", "a\x00b"])
def test_an_unusable_identifier_is_refused(name: str) -> None:
    with pytest.raises(ValueError, match="identifier"):
        RoleIdentifier.quote(name)


def test_the_seam_refuses_to_rewrite_the_ledger() -> None:
    guard = AppendOnlyGuard()
    ledger, other = table("event", column("x")), table("job", column("x"))

    for statement in (update(ledger).values(x=1), delete(ledger)):
        with pytest.raises(AppendOnlyViolation):
            guard._refuse(None, statement, None, None, None)
    for statement in (update(other).values(x=1), select(ledger)):
        guard._refuse(None, statement, None, None, None)
