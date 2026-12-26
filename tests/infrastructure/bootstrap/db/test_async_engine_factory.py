# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The family's database layer builds async SQLAlchemy engines through one factory."""

from typing import Any

import pytest

from vibey.infrastructure.bootstrap.models.configuration_error import ConfigurationError
from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.bootstrap.services.interfaces.async_engine_factory_interface import (
    AsyncEngineFactoryInterface,
)


class RecordingCreator:
    """Stands where `create_async_engine` stands and remembers what it was asked for."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.built = object()

    def __call__(self, url: str, **options: Any) -> object:
        self.calls.append((url, options))
        return self.built


@pytest.mark.parametrize("scheme", ["postgres", "postgresql"])
def test_url_names_the_asyncpg_driver_for_both_postgres_schemes(scheme: str) -> None:
    assert AsyncEngineFactory().url(f"{scheme}://u@h/db") == "postgresql+asyncpg://u@h/db"


@pytest.mark.parametrize("dsn", ["postgresql+asyncpg://u@h/db", "sqlite:///x"])
def test_url_leaves_any_other_url_alone(dsn: str) -> None:
    assert AsyncEngineFactory().url(dsn) == dsn


@pytest.mark.parametrize(
    ("dsn", "expected"),
    [
        ("postgresql://u@h/db?sslmode=require", "postgresql+asyncpg://u@h/db?ssl=require"),
        (
            "postgresql+asyncpg://u@h/db?host=/s&sslmode=disable",
            "postgresql+asyncpg://u@h/db?host=/s&ssl=disable",
        ),
        ("sqlite:///x?sslmode=require", "sqlite:///x?sslmode=require"),
    ],
)
def test_url_spells_sslmode_as_the_asyncpg_dialect_takes_it(dsn: str, expected: str) -> None:
    """A libpq-style DSN that asyncpg accepts must still connect through an engine."""
    assert AsyncEngineFactory().url(dsn) == expected


def test_create_merges_pool_pre_ping_under_the_callers_options() -> None:
    creator = RecordingCreator()
    engines = AsyncEngineFactory(creator)

    built = engines.create("postgresql://u@h/db", pool_size=3)
    engines.create("postgresql://u@h/db", pool_pre_ping=False)

    assert built is creator.built
    assert creator.calls == [
        ("postgresql+asyncpg://u@h/db", {"pool_pre_ping": True, "pool_size": 3}),
        ("postgresql+asyncpg://u@h/db", {"pool_pre_ping": False}),
    ]


def test_from_env_reads_the_named_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VIBEY_TEST_ASYNC_DSN", "postgres://u@h/db")
    creator = RecordingCreator()

    AsyncEngineFactory(creator).from_env(dsn_env="VIBEY_TEST_ASYNC_DSN", pool_size=2)

    assert creator.calls == [
        ("postgresql+asyncpg://u@h/db", {"pool_pre_ping": True, "pool_size": 2})
    ]


def test_from_env_refuses_a_missing_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VIBEY_TEST_ASYNC_DSN", raising=False)
    creator = RecordingCreator()

    with pytest.raises(ConfigurationError):
        AsyncEngineFactory(creator).from_env(dsn_env="VIBEY_TEST_ASYNC_DSN")

    assert creator.calls == []


def test_the_factory_is_its_declared_seam() -> None:
    assert isinstance(AsyncEngineFactory(), AsyncEngineFactoryInterface)
