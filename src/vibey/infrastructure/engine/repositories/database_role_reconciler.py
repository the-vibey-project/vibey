# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio

import asyncpg

from vibey.infrastructure.engine.models.app_role_missing import AppRoleMissing
from vibey.infrastructure.engine.models.owner_cannot_create_role import OwnerCannotCreateRole
from vibey.infrastructure.engine.models.role_separation_refused import RoleSeparationRefused
from vibey.infrastructure.engine.repositories.app_role_grants import AppRoleGrants
from vibey.infrastructure.engine.repositories.interfaces.database_role_reconciler_interface import (
    DatabaseRoleReconcilerInterface,
)
from vibey.infrastructure.engine.repositories.ledger_guard import LedgerGuard
from vibey.infrastructure.engine.repositories.ledger_guard_inspector import OwnedConnection
from vibey.infrastructure.engine.repositories.postgres_migrator import PostgresMigrator
from vibey.infrastructure.engine.repositories.role_identifier import RoleIdentifier
from vibey.infrastructure.engine.repositories.scram_verifier import ScramVerifier


class DatabaseRoleReconciler(DatabaseRoleReconcilerInterface):
    """Makes the application role's privileges exactly the declared ones.

    Declared by `interfaces/ledger_guard_interface.py`. Runs on the owner's connection,
    after migrations, on every migration run -- so a table a migration adds is
    reachable by the application only once it is declared, and a grant someone added
    by hand is revoked at the next start. Also attaches the TRUNCATE guard to any
    partition added since the last run.
    """

    def __init__(self, grants: AppRoleGrants | None = None) -> None:
        if grants is None:
            grants = LedgerGuard.app_role_grants()
        self._grants = grants

    @property
    def grants(self) -> AppRoleGrants:
        return self._grants

    async def close_schema(self, owner: OwnedConnection) -> None:
        """Take CREATE on `public` away from every role but its owner, before any
        migration runs: a role that can create there can plant an operator or function
        that an unqualified name in the owner's SQL resolves to (review of #1100)."""
        async with owner.transaction():
            await owner.execute(LedgerGuard.SAFE_SEARCH_PATH)
            await owner.execute(LedgerGuard._LOCK, PostgresMigrator.LOCK_KEY)
            await owner.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")

    async def reconcile(
        self, owner: OwnedConnection, *, app_role: str, app_password: str | None = None
    ) -> None:
        async with owner.transaction():
            # Nothing another role created in `public` can be resolved in place of a
            # pg_catalog object for the rest of this transaction (review of #1100).
            await owner.execute(LedgerGuard.SAFE_SEARCH_PATH)
            # Serialized with every other migrate and reconcile of this database: two
            # init containers granting at once fail "tuple concurrently updated".
            await owner.execute(LedgerGuard._LOCK, PostgresMigrator.LOCK_KEY)
            await self._reconcile(owner, app_role=app_role, app_password=app_password)

    async def _reconcile(
        self, owner: OwnedConnection, *, app_role: str, app_password: str | None
    ) -> None:
        exists = await owner.fetchrow(
            LedgerGuard._APP_ROLE, app_role, f"public.{LedgerGuard.LEDGER_TABLE}"
        )
        if exists is None:
            if not app_password:
                raise AppRoleMissing(app_role)
            ddl = await owner.fetchval(
                "SELECT pg_catalog.format('CREATE ROLE %I LOGIN PASSWORD %L', $1::text, $2::text)",
                app_role,
                ScramVerifier.compute(app_password),
            )
            try:
                await owner.execute(ddl)
            except asyncpg.InsufficientPrivilegeError:
                raise OwnerCannotCreateRole(app_role) from None
        elif exists["rolsuper"]:
            raise RoleSeparationRefused(app_role, "it is a superuser")
        elif exists["rolcreaterole"]:
            raise RoleSeparationRefused(app_role, "it may create roles, and so grant itself any")
        elif exists["member"]:
            raise RoleSeparationRefused(app_role, "it is, or is a member of, the owner")
        role = RoleIdentifier.quote(app_role)
        database = RoleIdentifier.quote(
            str(await owner.fetchval("SELECT pg_catalog.current_database()"))
        )
        # The application role creates nothing: not in `public` (the PostgreSQL 14
        # default grants every role CREATE there), not a schema of its own.
        await owner.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        await owner.execute(f"REVOKE CREATE ON SCHEMA public FROM {role}")
        await owner.execute(f"REVOKE CREATE ON DATABASE {database} FROM {role}")
        await owner.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {role}")
        await owner.execute(f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {role}")
        await self._reset_defaults(owner, app_role, role)
        # PUBLIC's grants reach the application role too.
        for part in await owner.fetch(
            LedgerGuard._PARTITIONS, f"public.{LedgerGuard.LEDGER_TABLE}"
        ):
            await owner.execute(f"REVOKE ALL ON TABLE {part['name']} FROM PUBLIC")
        await owner.execute("REVOKE ALL ON TABLE public.event_seq FROM PUBLIC")
        await self._revoke_replication_role(owner, role)
        await owner.execute(f"GRANT USAGE ON SCHEMA public TO {role}")
        for table, privileges in self._grants.tables.items():
            await owner.execute(
                f"GRANT {', '.join(privileges)} ON TABLE public.{RoleIdentifier.quote(table)} "
                f"TO {role}"
            )
        for sequence, privileges in self._grants.sequences.items():
            await owner.execute(
                f"GRANT {', '.join(privileges)} ON SEQUENCE "
                f"public.{RoleIdentifier.quote(sequence)} TO {role}"
            )
        for function in self._grants.functions:
            # Every overload: migrations replaced append_event's signature. With this
            # search_path a regprocedure prints schema-qualified.
            for signature in await owner.fetch(
                "SELECT p.oid::pg_catalog.regprocedure::pg_catalog.text AS sig "
                "FROM pg_catalog.pg_proc p "
                "WHERE p.proname OPERATOR(pg_catalog.=) $1 "
                "AND p.pronamespace OPERATOR(pg_catalog.=) 'public'::pg_catalog.regnamespace",
                function,
            ):
                await owner.execute(f"GRANT EXECUTE ON FUNCTION {signature['sig']} TO {role}")
        await owner.execute("SELECT public.ledger_guard_partitions()")

    @staticmethod
    async def _reset_defaults(owner: OwnedConnection, app_role: str, role: str) -> None:
        """Default privileges that would hand the application role the next table a
        migration creates, revoked where they were declared."""
        for entry in await owner.fetch(LedgerGuard._DEFAULT_ACL, app_role):
            scope = f" IN SCHEMA {RoleIdentifier.quote(entry['schema'])}" if entry["schema"] else ""
            await owner.execute(
                f"ALTER DEFAULT PRIVILEGES FOR ROLE {RoleIdentifier.quote(entry['grantor'])}"
                f"{scope} REVOKE ALL ON {entry['kind']} FROM {role}"
            )

    @staticmethod
    async def _revoke_replication_role(owner: OwnedConnection, role: str) -> None:
        """`SET session_replication_role = replica` silences every trigger. Only a
        superuser may set it unless granted (PostgreSQL 15+); revoke any grant.

        An owner that may not revoke it leaves it for the inspector to report -- that, and
        only that, is tolerated. The grant lives in `pg_parameter_acl`, one row for the
        whole cluster, so two reconciles on different databases of one cluster can race on
        it, and a per-database advisory lock does not serialize them: the loser gets
        `tuple concurrently updated`, or `tuple concurrently deleted` when the winner's
        REVOKE emptied the ACL and removed the row. Both are retried. Every other error is raised: it used
        to be swallowed with the rest, and the trigger-silencing grant stayed in place
        without a word (CI, PostgreSQL 16, 2026-10-01).
        """
        if int(str(await owner.fetchval("SHOW server_version_num"))) < 150000:
            return
        sql = f"REVOKE SET ON PARAMETER session_replication_role FROM PUBLIC, {role}"
        attempt = 0
        while True:
            try:
                async with owner.transaction():
                    await owner.execute(sql)
                return
            except asyncpg.InsufficientPrivilegeError:
                return
            except asyncpg.InternalServerError as exc:
                attempt += 1
                raced = any(message in str(exc) for message in LedgerGuard._CATALOG_RACE)
                if not raced or attempt >= LedgerGuard._REVOKE_ATTEMPTS:
                    raise
                await asyncio.sleep(LedgerGuard._REVOKE_BACKOFF_SECONDS * attempt)
