# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Final

type Connector = Callable[..., Awaitable[Any]]


class LocalAuth:
    """Does the database let a role that could rewrite the ledger in without scram-sha-256?
    (ADR-0055, ADR-0061)

    Splitting the roles keeps the ledger append-only only while nobody can simply connect
    as the owner or a superuser. A local PostgreSQL commonly accepts `trust` or `peer`
    connections on its socket: any process running as the operator's OS user then connects
    as a superuser with no DSN and no password at all, and the split protects nothing.

    `LocalAuthProbe` finds out two ways and says which it could not:

    1. **It tries.** For the ledger's owner and every login superuser, it attempts a
       connection with an empty password: on the application DSN's own host and, when that
       host is local, on each local socket directory. One that is let in is a failure.
    2. **It reads `pg_hba_file_rules`** when the connecting role may (a superuser, or one
       granted it): a `trust`, `peer` or `ident` rule that can match the owner or a
       superuser is a failure, and so -- under sub-doctrine 10.j, which makes
       scram-sha-256 the only method (ADR-0061) -- is an `md5` or `password` rule, which
       asks for a password but proves it weakly or sends it in clear.

    It also reads `password_encryption`: a server that stores new passwords as anything but
    a SCRAM verifier fails, because a password it stores that way cannot be proven by
    scram-sha-256.

    A pass needs every attempt refused, the rules read and clean, and SCRAM storage.
    Anything less is `unknown`, printed as such -- never a pass. Declared by
    `interfaces/local_auth_interface.py` (ADR-0016).
    """

    DEFAULT_SOCKET_DIRS: Final = ("/tmp", "/var/run/postgresql", "/run/postgresql")  # nosec B108 - PostgreSQL's socket directories, probed read-only

    PASSWORDLESS_METHODS: Final = ("trust", "peer", "ident")

    WEAK_PASSWORD_METHODS: Final = ("md5", "password")

    REQUIRED_METHOD: Final = "scram-sha-256"

    _LOCAL_HOSTS: Final = frozenset({"localhost", "127.0.0.1", "::1"})

    _PRIVILEGED_ROLES = """
SELECT DISTINCT rolname FROM (
    SELECT pg_get_userbyid(relowner) AS rolname FROM pg_class WHERE oid = to_regclass('event')
    UNION
    SELECT r.rolname FROM pg_roles r, pg_class c
     WHERE c.oid = to_regclass('event') AND r.rolcanlogin
       AND pg_has_role(r.oid, c.relowner, 'MEMBER')
    UNION
    SELECT rolname FROM pg_roles WHERE rolsuper AND rolcanlogin
) roles
WHERE rolname IS NOT NULL
ORDER BY rolname
"""

    _HBA = """
SELECT line_number, type, database, user_name, auth_method
FROM pg_hba_file_rules
WHERE error IS NULL AND auth_method = ANY($1::text[])
ORDER BY line_number
"""

    _ENCRYPTION = "SELECT current_setting('password_encryption')"

    _MEMBER_OF = """
SELECT CASE WHEN EXISTS (SELECT 1 FROM pg_roles WHERE rolname = $2)
            THEN pg_has_role($1, $2, 'MEMBER') ELSE false END
"""
