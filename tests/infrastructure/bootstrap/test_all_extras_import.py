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
        "vibey.infrastructure.bootstrap.transports.adx",
        "vibey.infrastructure.bootstrap.transports.event_hubs",
        "vibey.infrastructure.bootstrap.transports.panther",
        "vibey.infrastructure.bootstrap.transports.blob",
        "vibey.infrastructure.bootstrap.transports.sql",
        "vibey.infrastructure.bootstrap.transports.nosql",
        "vibey.infrastructure.bootstrap.db",
        "vibey.infrastructure.bootstrap.db.migrations",
        "vibey.infrastructure.bootstrap.db.outbox",
        "vibey.infrastructure.bootstrap.email",
        "vibey.infrastructure.bootstrap.http",
        "vibey.infrastructure.bootstrap.http.async_client",
        "vibey.infrastructure.bootstrap.documentdb",
        "vibey.infrastructure.bootstrap.aks",
        "vibey.infrastructure.bootstrap.aks.leader_election",
        "vibey.infrastructure.bootstrap.governance",
        "vibey.infrastructure.bootstrap.auth.hmac",
        "vibey.infrastructure.bootstrap.servicebus.async_ext",
        "vibey.infrastructure.bootstrap.contrib.scaffold",
    ],
)
def test_v3_modules_import(module: str) -> None:
    assert _import(module) is None


def test_all_transport_factories_soft_noop() -> None:
    from vibey.infrastructure.bootstrap.transports.adx import make_adx_handler
    from vibey.infrastructure.bootstrap.transports.blob import make_blob_handler
    from vibey.infrastructure.bootstrap.transports.event_hubs import make_event_hubs_handler
    from vibey.infrastructure.bootstrap.transports.nosql import make_nosql_handler
    from vibey.infrastructure.bootstrap.transports.panther import make_panther_handler
    from vibey.infrastructure.bootstrap.transports.sql import make_sql_handler
    from vibey.infrastructure.bootstrap.transports.sumologic import make_sumo_logic_handler

    assert make_adx_handler() is None
    assert make_event_hubs_handler() is None
    assert make_blob_handler() is None
    assert make_nosql_handler() is None
    assert make_panther_handler() is None
    assert make_sql_handler() is None
    assert make_sumo_logic_handler() is None


def test_version_matches_pyproject() -> None:
    """``__version__`` must agree with ``[project] version``.

    The version is hand-maintained in two places, and CI's dev-build step
    rewrites both. Pinning a literal here just broke every release; asserting
    the two copies agree tests the invariant that actually matters — and needs
    no edit at release time.
    """
    import tomllib
    from pathlib import Path

    from vibey.bootstrap.bootstrap import package_facade as ab

    pyproject = Path(__file__).resolve().parents[3] / "pyproject.toml"
    with pyproject.open("rb") as fh:
        declared = tomllib.load(fh)["project"]["version"]

    assert ab.__version__ == declared


def test_top_level_v3_exports() -> None:
    from vibey.bootstrap.bootstrap import package_facade as ab

    for name in (
        "configure_transports",
        "build_session",
        "AcsEmailSender",
        "build_info",
        "drain_outbox",
    ):
        assert hasattr(ab, name), f"missing top-level export: {name}"

    from vibey.infrastructure.bootstrap.aks.leader_election import LeaderElection
    from vibey.infrastructure.bootstrap.servicebus.async_ext import ReplayGuard

    assert LeaderElection is not None
    assert ReplayGuard is not None
