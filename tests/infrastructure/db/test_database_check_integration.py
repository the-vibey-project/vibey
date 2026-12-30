# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`DatabaseCheck` against a real, migrated database (#769)."""

import os
from pathlib import Path

from tests.db_roles import TestDatabaseRoles
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.infrastructure.engine.services.database_check import DatabaseCheck


async def _bootstrapped() -> str:
    dsn = os.environ["VIBEY_TEST_DATABASE_URL"]
    await TestDatabaseRoles.from_environ(os.environ).restore(dsn, BootstrapSupport.migrations_dir())
    return dsn


async def test_applied_migrations_pass_after_bootstrap() -> None:
    dsn = await _bootstrapped()
    checks = await DatabaseCheck().run(dsn, BootstrapSupport.migrations_dir())
    assert all(c.ok for c in checks), checks
    assert [c.name for c in checks] == ["database", "migrations"]


async def test_a_version_the_database_has_not_seen_is_named(tmp_path: Path) -> None:
    dsn = await _bootstrapped()
    for sql in BootstrapSupport.migrations_dir().glob("*.sql"):
        (tmp_path / sql.name).write_text(sql.read_text())
    (tmp_path / "9999_from_a_newer_image.sql").write_text("SELECT 1;")
    checks = await DatabaseCheck().run(dsn, tmp_path)
    assert checks[1].detail == "pending: 9999_from_a_newer_image; run `vibey migrate`"
