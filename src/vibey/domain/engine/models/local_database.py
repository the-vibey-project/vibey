# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from typing import Final


class LocalDatabase:
    """The names a local vibey database is made with, and the password file that keeps its secrets.

    `vibey install --database` makes the two roles ADR-0055 separates -- the schema's owner and the
    application role -- and the database the owner owns. Their passwords never appear in a DSN, on
    a command line or in vibey's output: they live in libpq's own password file (`~/.pgpass`), which
    `psql`, libpq and asyncpg all read, so each role's DSN is password-free and every connection
    still proves a password with scram-sha-256 (sub-doctrine 10.j, ADR-0061).

    Pure rules only: what a name may be, the DSN each role connects with, and how password-file
    lines are read and added. Reading and writing the file is the infrastructure's.

    Declared by `interfaces/local_database_interface.py` (ADR-0016).
    """

    _IDENTIFIER: Final = re.compile(r"[a-z_][a-z0-9_]{0,62}")

    _HOST_BREAKERS: Final = frozenset(":/@ ?#")

    _MAX_PORT: Final = 65535

    _FIELDS: Final = 5
