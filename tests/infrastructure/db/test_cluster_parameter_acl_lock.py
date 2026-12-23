# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The test harness's cluster-wide lock is one lock for every worker.

Each xdist worker points ``VIBEY_TEST_DATABASE_URL`` at its own clone database, and what the
lock protects, a parameter grant to the shared role, belongs to the whole server. A lock file
named from that URL gave every worker a lock of its own.
"""

import os
import subprocess
import sys
from pathlib import Path

from tests.db_roles import ClusterParameterAclLock

ANOTHER_WORKER = """
import fcntl, os
from tests.db_roles import ClusterParameterAclLock

handle = os.open(ClusterParameterAclLock._path(), os.O_CREAT | os.O_RDWR, 0o600)
try:
    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    print("held")
else:
    print("free")
"""


def _seen_by_another_worker() -> str:
    env = {**os.environ, "VIBEY_TEST_DATABASE_URL": "postgresql://u@localhost:5432/another_worker"}
    return subprocess.run(
        [sys.executable, "-c", ANOTHER_WORKER],
        cwd=Path(__file__).resolve().parents[3],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


async def test_a_worker_on_another_database_finds_the_lock_held() -> None:
    async with ClusterParameterAclLock.held():
        assert _seen_by_another_worker() == "held"
