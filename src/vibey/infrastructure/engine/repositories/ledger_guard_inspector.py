# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncpg

from vibey.infrastructure.engine.repositories.interfaces.ledger_guard_inspector_interface import (
    LedgerGuardInspectorInterface,
)
from vibey.infrastructure.engine.repositories.ledger_guard import LedgerGuard
from vibey.infrastructure.engine.repositories.ledger_guard_status import LedgerGuardStatus

# A connection a caller holds: straight from asyncpg, or borrowed from its pool.
type OwnedConnection = asyncpg.pool.PoolConnectionProxy | asyncpg.Connection


class LedgerGuardInspector(LedgerGuardInspectorInterface):
    """Reports, from the application's own connection, whether the guard is in force.

    Declared by `interfaces/ledger_guard_interface.py`. Reads catalogs only, so any role
    can run it. The guard is in force when the connecting role is not a superuser, does
    not own the ledger (directly or through membership), holds none of UPDATE, DELETE
    or TRUNCATE on it or on any of its partitions, and the triggers of migrations 0016/0017
    are present and enabled on every one of them.

    `allowed_definers` names the SECURITY DEFINER functions the application role may
    call without failing the guard. It defaults to the reviewed, declared set.
    """

    def __init__(
        self, allowed_definers: frozenset[str] = LedgerGuard.ALLOWED_SECURITY_DEFINERS
    ) -> None:
        self._allowed_definers = allowed_definers

    async def inspect(self, conn: OwnedConnection) -> LedgerGuardStatus:
        async with conn.transaction():
            await conn.execute(LedgerGuard.SAFE_SEARCH_PATH)
            return await self._inspect(conn)

    async def _inspect(self, conn: OwnedConnection) -> LedgerGuardStatus:
        ledger = f"public.{LedgerGuard.LEDGER_TABLE}"
        # A select with no FROM: exactly one row, whatever the catalogs hold.
        (row,) = await conn.fetch(LedgerGuard._ROLE, ledger, LedgerGuard.REFUSE_REWRITE)
        role = str(row["role"])
        if row["owner"] is None:
            return LedgerGuardStatus(role, ("the ledger table does not exist (unmigrated)",))
        problems: list[str] = []
        if row["superuser"]:
            problems.append("it connects as a superuser")
        if row["owns"]:
            problems.append(f"it owns the ledger (as {row['owner']} or a member of it)")
        if row["create_in_public"]:
            problems.append("it may CREATE in schema public")
        if row["create_in_database"]:
            problems.append("it may CREATE schemas in this database")
        if await self._may_set_replication_role(conn):
            problems.append("it may SET session_replication_role, which silences triggers")
        if row["refuse_sha256"] != LedgerGuard.REFUSE_REWRITE_SHA256:
            problems.append(
                f"{LedgerGuard.REFUSE_REWRITE} is not the function the migrations installed"
            )
        owned = [f"{o['name']} ({o['kind']})" for o in await conn.fetch(LedgerGuard._OWNED)]
        if owned:
            shown = ", ".join(owned[: LedgerGuard._OWNED_SHOWN])
            more = len(owned) - LedgerGuard._OWNED_SHOWN
            problems.append(f"it owns {shown}" + (f" and {more} more" if more > 0 else ""))
        for definer in await conn.fetch(LedgerGuard._DEFINERS, ledger):
            if definer["name"] not in self._allowed_definers:
                problems.append(
                    f"it may call SECURITY DEFINER {definer['name']}, "
                    f"which runs as {definer['runs_as']}"
                )
        for part in await conn.fetch(LedgerGuard._PARTITIONS, ledger):
            name = str(part["name"])
            held = [
                privilege
                for privilege in LedgerGuard.REWRITE_PRIVILEGES
                if await conn.fetchval(
                    "SELECT pg_catalog.has_table_privilege($1, $2)", name, privilege
                )
            ]
            if held:
                problems.append(f"it holds {', '.join(held)} on {name}")
            problems.extend(await self._trigger_problems(conn, name))
        return LedgerGuardStatus(role, tuple(problems))

    @staticmethod
    async def _may_set_replication_role(conn: OwnedConnection) -> bool:
        """Parameter privileges exist from PostgreSQL 15; before that only a superuser
        may set session_replication_role, and a superuser is reported already."""
        if int(str(await conn.fetchval("SHOW server_version_num"))) < 150000:
            return False
        return bool(
            await conn.fetchval(
                "SELECT pg_catalog.has_parameter_privilege('session_replication_role', 'SET')"
            )
        )

    @staticmethod
    async def _trigger_problems(conn: OwnedConnection, name: str) -> list[str]:
        """Each guard trigger present, firing for every session ('O' origin, 'A'
        always -- not 'R' replica-only or 'D' disabled), on the right events, calling
        the right function."""
        found = {str(t["tgname"]): t for t in await conn.fetch(LedgerGuard._TRIGGERS, name)}
        problems: list[str] = []
        for trigger in (LedgerGuard.TRUNCATE_GUARD_TRIGGER, LedgerGuard.ROW_GUARD_TRIGGER):
            row = found.get(trigger)
            if row is None:
                problems.append(f"{name} has no {trigger} trigger")
                continue
            if row["tgenabled"] == "D":
                problems.append(f"{trigger} is disabled on {name}")
            elif row["tgenabled"] not in ("O", "A"):
                problems.append(f"{trigger} is not enabled for every session on {name}")
            if row["function"] != LedgerGuard.REFUSE_REWRITE:
                problems.append(f"{trigger} on {name} does not call {LedgerGuard.REFUSE_REWRITE}")
            if row["tgtype"] != LedgerGuard.EXPECTED_TGTYPE[trigger]:
                problems.append(f"{trigger} on {name} does not fire {LedgerGuard._FIRES[trigger]}")
        return problems
