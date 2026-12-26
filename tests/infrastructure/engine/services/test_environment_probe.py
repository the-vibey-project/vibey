# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a test run ran in (#456, 8.e, ADR-0045 section 5)."""

import hashlib
import platform
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from tests.fakes import harness_environment as fake
from vibey.domain.engine.services.env_name_patterns import EnvNamePatterns
from vibey.infrastructure.engine.services import environment_probe as ep
from vibey.infrastructure.engine.services import orm_database_version_reader as reader
from vibey.infrastructure.engine.services.interfaces import (
    database_version_reader_interface,
    environment_probe_interface,
)

DSN = "VIBEY_TEST_DSN"


def _probe(**kwargs: object) -> ep.EnvironmentProbe:
    kwargs.setdefault("versions", fake.ScriptedDatabaseVersionReader())
    return ep.EnvironmentProbe(
        pass_env=EnvNamePatterns(("VIBEY_TEST_*",)),
        database_env=DSN,
        **kwargs,  # type: ignore[arg-type]
    )


class Dist:
    def __init__(self, name: str | None, version: str = "1.0") -> None:
        self.metadata = {"Name": name}
        self.version = version


def test_python_identity_shape() -> None:
    assert _probe().python_identity() == (
        f"{sys.implementation.name}-{platform.python_version()}-{sys.platform}-{platform.machine()}"
    )


def test_distributions_digest_is_order_independent() -> None:
    def digest(*dists: Dist) -> str:
        return _probe(distributions=lambda: dists).distributions_digest()

    one = digest(Dist("Typing_Extensions", "4.0"), Dist("a.b--c", "2"), Dist(None))
    two = digest(Dist("a-b-c", "2"), Dist("typing-extensions", "4.0"), Dist("A_B_C", "2"))
    assert one == two
    assert one == hashlib.sha256(b"a-b-c==2\ntyping-extensions==4.0").hexdigest()
    assert digest(Dist("a-b-c", "3")) != one


def test_distributions_digest_reads_this_interpreter() -> None:
    assert len(_probe().distributions_digest()) == 64


async def test_database_version_of_an_unset_dsn() -> None:
    versions = fake.ScriptedDatabaseVersionReader()
    probe = _probe(versions=versions)
    assert await probe.database_version({}) == "unset"
    assert await probe.database_version({DSN: ""}) == "unset"
    assert versions.dsns == []


async def test_database_version_of_an_unreachable_server() -> None:
    probe = _probe(versions=fake.ScriptedDatabaseVersionReader(fail=OSError("refused")))
    assert await probe.database_version({DSN: "postgresql://x/y"}) == "unreachable"


async def test_database_version_timeout_is_unreachable() -> None:
    probe = _probe(
        versions=fake.ScriptedDatabaseVersionReader(delay_seconds=5), timeout_seconds=0.05
    )
    assert await probe.database_version({DSN: "postgresql://x/y"}) == "unreachable"


async def test_probe_digests_values_and_returns_them() -> None:
    versions = fake.ScriptedDatabaseVersionReader("17.4")
    environment, values = await _probe(versions=versions).probe(
        {"VIBEY_TEST_B": "2", "VIBEY_TEST_A": "secret", "HOME": "/h", DSN: "postgresql://x/y"}
    )
    assert values == (
        ("VIBEY_TEST_A", "secret"),
        ("VIBEY_TEST_B", "2"),
        (DSN, "postgresql://x/y"),
    )
    assert environment.database == "17.4"
    assert [name for name, _ in environment.env] == [name for name, _ in values]
    assert "secret" not in repr(environment)
    assert versions.dsns == ["postgresql://x/y"]


class Orm:
    def __init__(self, info: tuple[int, ...] | None, *, fail: bool = False) -> None:
        self._info = info
        self._fail = fail
        self.disposed = False

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[SimpleNamespace]:
        if self._fail:
            raise OSError("refused")
        yield SimpleNamespace(dialect=SimpleNamespace(server_version_info=self._info))

    async def dispose(self) -> None:
        self.disposed = True


@pytest.mark.parametrize(("info", "expected"), [((17, 2), "17.2"), (None, "unknown")])
async def test_reader_reads_the_dialect_and_disposes(
    info: tuple[int, ...] | None, expected: str
) -> None:
    orm = Orm(info)
    found = reader.OrmDatabaseVersionReader(orm_factory=lambda dsn: orm)  # type: ignore[arg-type,return-value]
    assert await found.version("postgresql://x/y") == expected
    assert orm.disposed


async def test_reader_disposes_when_connecting_fails() -> None:
    orm = Orm(None, fail=True)
    found = reader.OrmDatabaseVersionReader(orm_factory=lambda dsn: orm)  # type: ignore[arg-type,return-value]
    with pytest.raises(OSError):
        await found.version("postgresql://x/y")
    assert orm.disposed


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(_probe(), environment_probe_interface.EnvironmentProbeInterface)
    for found in (reader.OrmDatabaseVersionReader(), fake.ScriptedDatabaseVersionReader()):
        assert isinstance(found, database_version_reader_interface.DatabaseVersionReaderInterface)
