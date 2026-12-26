# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""What a test run ran in, read from the requester's process (issue #456, ADR-0045
section 5)."""

import asyncio
import hashlib
import importlib.metadata
import platform
import re
import sys
from collections.abc import Callable, Iterable, Mapping

from vibey.domain.engine.models.test_environment import TestEnvironment
from vibey.domain.engine.services.interfaces.env_name_patterns_interface import (
    EnvNamePatternsInterface,
)
from vibey.infrastructure.engine.services.interfaces.database_version_reader_interface import (
    DatabaseVersionReaderInterface,
)
from vibey.infrastructure.engine.services.interfaces.environment_probe_interface import (
    EnvironmentProbeInterface,
)
from vibey.infrastructure.engine.services.orm_database_version_reader import (
    OrmDatabaseVersionReader,
)


class EnvironmentProbe(EnvironmentProbeInterface):
    """The interpreter, the installed distributions, the database server's version and the
    values of the chosen environment variables. A database that cannot be read is
    `unreachable`, which is a different key from any version, so nothing is reused across it."""

    def __init__(
        self,
        *,
        pass_env: EnvNamePatternsInterface,
        database_env: str,
        versions: DatabaseVersionReaderInterface | None = None,
        distributions: Callable[[], Iterable[importlib.metadata.Distribution]] | None = None,
        timeout_seconds: float = 2.0,
    ) -> None:
        self._pass_env = pass_env
        self._database_env = database_env
        self._versions = versions or OrmDatabaseVersionReader()
        self._distributions = distributions or importlib.metadata.distributions
        self._timeout_seconds = timeout_seconds

    def python_identity(self) -> str:
        return (
            f"{sys.implementation.name}-{platform.python_version()}-"
            f"{sys.platform}-{platform.machine()}"
        )

    def distributions_digest(self) -> str:
        found: set[str] = set()
        for distribution in self._distributions():
            name = distribution.metadata["Name"]
            if name:
                normalised = re.sub(r"[-_.]+", "-", name).lower()
                found.add(f"{normalised}=={distribution.version}")
        return hashlib.sha256("\n".join(sorted(found)).encode("utf-8")).hexdigest()

    async def database_version(self, environ: Mapping[str, str]) -> str:
        dsn = environ.get(self._database_env, "")
        if not dsn:
            return "unset"
        try:
            return await asyncio.wait_for(self._versions.version(dsn), self._timeout_seconds)
        except Exception:
            # Whatever the driver raised: an unreadable server is its own answer, not a failure
            # of the probe.
            return "unreachable"

    async def probe(
        self, environ: Mapping[str, str]
    ) -> tuple[TestEnvironment, tuple[tuple[str, str], ...]]:
        """The environment identity, and the pass-through values it digests."""
        values = tuple(sorted(self._pass_env.select(environ)))
        environment = TestEnvironment.from_values(
            python=self.python_identity(),
            distributions=self.distributions_digest(),
            database=await self.database_version(environ),
            values=values,
        )
        return environment, values
