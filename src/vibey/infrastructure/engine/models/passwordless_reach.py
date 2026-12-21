# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Final

type Connector = Callable[..., Awaitable[Any]]


class PasswordlessReach:
    """Can the app DSN's database be opened with no password, from the worker's OS user?

    vibey keeps `VIBEY_PG_URL` out of every model-driven process (SECURITY.md §5). That
    protects the queue and the ledger only while holding the DSN is what it takes to reach
    them. A local PostgreSQL commonly accepts `trust` or `peer` authentication on its
    socket or on localhost: any process running as the worker's OS user -- every engine
    session and gate command is one -- then connects as that user, or as the DSN's own
    role, without the DSN and without a password. Review reproduced exactly that, as the
    operator's own user, on a development machine.

    `PasswordlessReachProbe` finds out the direct way: it tries. For the DSN's role and the
    OS user, on the DSN's own host and -- when that host is local -- on each local socket
    directory, it attempts a connection to the DSN's database with an empty password
    (which also keeps libpq's `PGPASSWORD` and passfile out of it). One that is let in is a
    failure; attempts that are all refused are a pass; no attempt reaching the server is
    unknown, never a pass. It is a failure, not a warning: sub-doctrine 10.j (ADR-0061) makes
    scram-sha-256 the only way any connection the project configures authenticates, local
    or remote, so a trusted local database is no longer a choice `vibey doctor` lets pass.

    Declared by `interfaces/passwordless_reach_interface.py` (ADR-0016).
    """

    DEFAULT_SOCKET_DIRS: Final = ("/tmp", "/var/run/postgresql", "/run/postgresql")  # nosec B108

    _LOCAL_HOSTS: Final = frozenset({"localhost", "127.0.0.1", "::1"})
