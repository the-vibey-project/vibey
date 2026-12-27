# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from vibey.infrastructure.engine.repositories.interfaces.ledger_guard_interface import (
    LedgerGuardInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.app_role_grants import AppRoleGrants


class LedgerGuard(LedgerGuardInterface):
    """The ledger is append-only by the database, not by convention (ADR-0055).

    Two roles, two DSNs:

    - **The owner** (`VIBEY_PG_MIGRATE_URL`) runs migrations and owns every table. It is
      only ever used to migrate and to reconcile the application role's grants.
    - **The application role** (`VIBEY_PG_URL`) is what every worker, CLI command,
      operator and KEDA scaler connects as. It holds exactly `APP_ROLE_GRANTS` -- the
      privileges the application's own queries need, and on the ledger only `SELECT` and
      `INSERT` -- and owns nothing, so it can neither rewrite the ledger nor disable the
      triggers (migration 0016) that refuse a rewrite.

    `DatabaseRoleReconciler` makes the application role's privileges exactly the declared
    ones, on every migration run. `LedgerGuardInspector` answers, from the application's own
    connection, whether the guard is in force -- and names every reason it is not. A
    single-DSN install (the application connecting as the owner or a superuser) still runs,
    so upgrading never strands an install; but it is reported loudly at every start and
    fails `vibey doctor` until the operator splits the roles (12.e).

    Declared by `interfaces/ledger_guard_interface.py` (ADR-0016).
    """

    LEDGER_TABLE: Final = "event"

    ROW_GUARD_TRIGGER: Final = "event_append_only"

    TRUNCATE_GUARD_TRIGGER: Final = "event_no_truncate"

    REWRITE_PRIVILEGES: Final = ("UPDATE", "DELETE", "TRUNCATE")

    REFUSE_REWRITE: Final = "public.ledger_refuse_rewrite()"

    REFUSE_REWRITE_SHA256: Final = (
        "8fbd6b11105ab01ad28442194ae962357a6705fb8537e71f5470a684164557b0"
    )

    EXPECTED_TGTYPE: Final = {"event_append_only": 1 | 2 | 8 | 16, "event_no_truncate": 2 | 32}

    _FIRES: Final = {
        "event_append_only": "BEFORE UPDATE OR DELETE",
        "event_no_truncate": "BEFORE TRUNCATE",
    }

    @classmethod
    @functools.cache
    def app_role_grants(cls) -> AppRoleGrants:
        from vibey.infrastructure.engine.repositories.app_role_grants import AppRoleGrants

        return AppRoleGrants(
            tables=MappingProxyType(
                {
                    # The ledger: read and append. Never UPDATE, DELETE or TRUNCATE.
                    "event": ("SELECT", "INSERT"),
                    # append_event's per-project counter: INSERT ... ON CONFLICT DO UPDATE ... RETURNING.
                    "event_seq": ("SELECT", "INSERT", "UPDATE"),
                    "project": ("SELECT", "INSERT", "UPDATE"),
                    # The claim is SELECT ... FOR UPDATE SKIP LOCKED, which needs UPDATE.
                    "job": ("SELECT", "INSERT", "UPDATE"),
                    "job_dependency": ("SELECT", "INSERT"),
                    # Undispatched jobs (migration 0025): written with the job, then marked sent.
                    "job_outbox": ("SELECT", "INSERT", "UPDATE"),
                    "handoff": ("SELECT", "INSERT"),
                    # Sealed segments (migration 0026): a verified copy, append-only.
                    "ledger_segment": ("SELECT", "INSERT"),
                    # Upserts: INSERT ... ON CONFLICT DO UPDATE.
                    "engine_health": ("SELECT", "INSERT", "UPDATE"),
                    "rotation_cursor": ("SELECT", "INSERT", "UPDATE"),
                    "human_gate": ("SELECT", "INSERT", "UPDATE"),
                    # The surface lanes (migration 0024): state that is updated, never deleted.
                    "surface_operation": ("SELECT", "INSERT", "UPDATE"),
                    "surface_dead_letter": ("SELECT", "INSERT", "UPDATE"),
                    # ACP sessions and their logs (migration 0023): append-only, as the ledger is.
                    "acp_session": ("SELECT", "INSERT"),
                    "acp_session_event": ("SELECT", "INSERT"),
                    # Read by the cluster preflight's migrations check; written only by the owner.
                    "schema_migration": ("SELECT",),
                    # The forge-state ledger (migration 0027): appended and read, no more.
                    "forge_record": ("SELECT", "INSERT"),
                    "forge_capture": ("SELECT", "INSERT"),
                }
            ),
            # `vibey queue bump` draws bump_seq with nextval().
            sequences=MappingProxyType({"job_bump_seq": ("USAGE",)}),
            functions=("append_event",),
        )

    SAFE_SEARCH_PATH: Final = "SET LOCAL search_path = pg_catalog, pg_temp"

    _ROLE = """
SELECT CURRENT_USER AS role,
       (SELECT r.rolsuper FROM pg_catalog.pg_roles r
         WHERE r.rolname OPERATOR(pg_catalog.=) CURRENT_USER) AS superuser,
       (SELECT pg_catalog.pg_get_userbyid(c.relowner) FROM pg_catalog.pg_class c
         WHERE c.oid OPERATOR(pg_catalog.=) pg_catalog.to_regclass($1)) AS owner,
       (SELECT pg_catalog.pg_has_role(CURRENT_USER, c.relowner, 'MEMBER')
          FROM pg_catalog.pg_class c
         WHERE c.oid OPERATOR(pg_catalog.=) pg_catalog.to_regclass($1)) AS owns,
       pg_catalog.has_schema_privilege('public', 'CREATE') AS create_in_public,
       pg_catalog.has_database_privilege(pg_catalog.current_database(), 'CREATE')
           AS create_in_database,
       (SELECT pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(p.prosrc, 'UTF8')), 'hex')
          FROM pg_catalog.pg_proc p
         WHERE p.oid OPERATOR(pg_catalog.=) pg_catalog.to_regprocedure($2)) AS refuse_sha256
"""

    _PARTITIONS = """
SELECT t.relid::pg_catalog.regclass::pg_catalog.text AS name
FROM pg_catalog.pg_partition_tree(pg_catalog.to_regclass($1)) t
"""

    _TRIGGERS = """
SELECT g.tgname::pg_catalog.text AS tgname, g.tgenabled::pg_catalog.text AS tgenabled,
       g.tgtype::pg_catalog.int4 AS tgtype,
       g.tgfoid::pg_catalog.regprocedure::pg_catalog.text AS function
FROM pg_catalog.pg_trigger g
WHERE g.tgrelid OPERATOR(pg_catalog.=) pg_catalog.to_regclass($1)
"""

    _OWNED = """
WITH me AS (
    SELECT r.oid FROM pg_catalog.pg_roles r
    WHERE r.rolname OPERATOR(pg_catalog.=) CURRENT_USER
), spaces AS (
    SELECT n.oid FROM pg_catalog.pg_namespace n
    WHERE n.nspname OPERATOR(pg_catalog.!~) '^pg_(toast_)?temp_'
      AND n.nspname OPERATOR(pg_catalog.<>) ALL (ARRAY['pg_catalog', 'information_schema', 'pg_toast'])
)
SELECT c.oid::pg_catalog.regclass::pg_catalog.text AS name, 'relation' AS kind
  FROM pg_catalog.pg_class c
 WHERE c.relowner OPERATOR(pg_catalog.=) (SELECT oid FROM me)
   AND c.relnamespace IN (SELECT oid FROM spaces)
UNION ALL
SELECT p.oid::pg_catalog.regprocedure::pg_catalog.text, 'function'
  FROM pg_catalog.pg_proc p
 WHERE p.proowner OPERATOR(pg_catalog.=) (SELECT oid FROM me)
   AND p.pronamespace IN (SELECT oid FROM spaces)
UNION ALL
SELECT o.oid::pg_catalog.regoperator::pg_catalog.text, 'operator'
  FROM pg_catalog.pg_operator o
 WHERE o.oprowner OPERATOR(pg_catalog.=) (SELECT oid FROM me)
   AND o.oprnamespace IN (SELECT oid FROM spaces)
UNION ALL
SELECT n.nspname::pg_catalog.text, 'schema'
  FROM pg_catalog.pg_namespace n
 WHERE n.nspowner OPERATOR(pg_catalog.=) (SELECT oid FROM me)
   AND n.oid IN (SELECT oid FROM spaces)
ORDER BY 1
"""

    _DEFINERS = """
SELECT p.oid::pg_catalog.regprocedure::pg_catalog.text AS name,
       pg_catalog.pg_get_userbyid(p.proowner) AS runs_as
  FROM pg_catalog.pg_proc p
  JOIN pg_catalog.pg_namespace n ON n.oid OPERATOR(pg_catalog.=) p.pronamespace
 WHERE p.prosecdef
   AND n.nspname OPERATOR(pg_catalog.<>) ALL (ARRAY['pg_catalog', 'information_schema'])
   AND pg_catalog.has_function_privilege(p.oid, 'EXECUTE')
   AND (p.proowner OPERATOR(pg_catalog.=) (
            SELECT c.relowner FROM pg_catalog.pg_class c
             WHERE c.oid OPERATOR(pg_catalog.=) pg_catalog.to_regclass($1))
        OR (SELECT r.rolsuper FROM pg_catalog.pg_roles r
             WHERE r.oid OPERATOR(pg_catalog.=) p.proowner))
 ORDER BY 1
"""

    ALLOWED_SECURITY_DEFINERS: Final[frozenset[str]] = frozenset()

    _OWNED_SHOWN: Final = 5

    _LOCK: Final = "SELECT pg_catalog.pg_advisory_xact_lock($1)"

    _REVOKE_ATTEMPTS: Final = 5

    """How many times a REVOKE that raced another reconcile on the same cluster is tried."""

    _REVOKE_BACKOFF_SECONDS: Final = 0.05

    """Linear backoff between those attempts; the race resolves in milliseconds."""

    _CATALOG_RACE: Final = (
        "tuple concurrently updated",
        "tuple concurrently deleted",
        "cache lookup failed for parameter ACL",
    )

    """The messages PostgreSQL raises when another session changed or removed the same
`pg_parameter_acl` row first: updated or deleted under the REVOKE (CI, PostgreSQL 16,
2026-10-01), or dropped between the catalog lookup and its use (CI, PostgreSQL 18,
2026-10-01). Each is the same race; every other error is still raised."""

    _APP_ROLE: Final = """
SELECT r.rolsuper, r.rolcreaterole,
       pg_catalog.pg_has_role($1, CURRENT_USER, 'MEMBER')
       OR COALESCE((SELECT pg_catalog.pg_has_role($1, c.relowner, 'MEMBER')
                      FROM pg_catalog.pg_class c
                     WHERE c.oid OPERATOR(pg_catalog.=) pg_catalog.to_regclass($2)), false)
           AS member
  FROM pg_catalog.pg_roles r
 WHERE r.rolname OPERATOR(pg_catalog.=) $1
"""

    _DEFAULT_ACL: Final = """
SELECT pg_catalog.pg_get_userbyid(d.defaclrole) AS grantor,
       n.nspname::pg_catalog.text AS schema,
       CASE d.defaclobjtype WHEN 'r' THEN 'TABLES' WHEN 'S' THEN 'SEQUENCES'
            WHEN 'f' THEN 'FUNCTIONS' WHEN 'T' THEN 'TYPES' ELSE 'SCHEMAS' END AS kind
  FROM pg_catalog.pg_default_acl d
  LEFT JOIN pg_catalog.pg_namespace n ON n.oid OPERATOR(pg_catalog.=) d.defaclnamespace
 WHERE EXISTS (
       SELECT 1 FROM pg_catalog.aclexplode(d.defaclacl) a
        WHERE a.grantee OPERATOR(pg_catalog.=) (
              SELECT r.oid FROM pg_catalog.pg_roles r
               WHERE r.rolname OPERATOR(pg_catalog.=) $1))
"""
