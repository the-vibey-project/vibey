# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Smoke-test that every optional extra imports cleanly when installed."""

from __future__ import annotations

import importlib

import pytest


def _import(module: str) -> None:
    importlib.import_module(module)


@pytest.mark.parametrize(
    "module",
    [
        "vibey.infrastructure.bootstrap.controllers.adx_handler",
        "vibey.infrastructure.bootstrap.controllers.event_hubs_handler",
        "vibey.infrastructure.bootstrap.services.panther",
        "vibey.infrastructure.bootstrap.controllers.blob_handler",
        "vibey.infrastructure.bootstrap.controllers.sql_handler",
        "vibey.infrastructure.bootstrap.controllers.no_sql_handler",
        "vibey.infrastructure.bootstrap.repositories.db",
        "vibey.infrastructure.bootstrap.repositories.migrations",
        "vibey.infrastructure.bootstrap.repositories.outbox",
        "vibey.infrastructure.bootstrap.services.acs_email_sender",
        "vibey.infrastructure.bootstrap.controllers.http",
        "vibey.infrastructure.bootstrap.controllers.async_client",
        "vibey.infrastructure.bootstrap.services.documentdb",
        "vibey.infrastructure.bootstrap.services.aks",
        "vibey.infrastructure.bootstrap.services.leader_election",
        "vibey.infrastructure.bootstrap.services.governance",
        "vibey.infrastructure.bootstrap.services.hmac",
        "vibey.infrastructure.bootstrap.services.async_ext",
        "vibey.infrastructure.bootstrap.services.scaffold",
    ],
)
def test_v3_modules_import(module: str) -> None:
    assert _import(module) is None


def test_all_transport_factories_soft_noop() -> None:
    from vibey.infrastructure.bootstrap.controllers.adx_handler import AdxHandler
    from vibey.infrastructure.bootstrap.controllers.blob_handler import BlobHandler
    from vibey.infrastructure.bootstrap.controllers.event_hubs_handler import EventHubsHandler
    from vibey.infrastructure.bootstrap.controllers.no_sql_handler import NoSqlHandler
    from vibey.infrastructure.bootstrap.controllers.sql_handler import SqlHandler
    from vibey.infrastructure.bootstrap.controllers.sumo_logic_handler import SumoLogicHandler
    from vibey.infrastructure.bootstrap.services.panther import Panther

    assert AdxHandler.make_adx_handler() is None
    assert EventHubsHandler.make_event_hubs_handler() is None
    assert BlobHandler.make_blob_handler() is None
    assert NoSqlHandler.make_nosql_handler() is None
    assert Panther.make_panther_handler() is None
    assert SqlHandler.make_sql_handler() is None
    assert SumoLogicHandler.make_sumo_logic_handler() is None


def test_version_matches_pyproject() -> None:
    """``__version__`` must agree with ``[project] version``.

    The version is hand-maintained in two places, and CI's dev-build step
    rewrites both. Pinning a literal here just broke every release; asserting
    the two copies agree tests the invariant that actually matters — and needs
    no edit at release time.
    """
    import tomllib
    from pathlib import Path

    from vibey.domain.engine.models.vibey_version import VibeyVersion

    pyproject = Path(__file__).resolve().parents[3] / "pyproject.toml"
    with pyproject.open("rb") as fh:
        declared = tomllib.load(fh)["project"]["version"]

    assert declared == VibeyVersion.CURRENT
