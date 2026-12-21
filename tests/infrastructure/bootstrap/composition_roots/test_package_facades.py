"""The thin package facades under vibey.bootstrap name their package and re-export its API."""

from __future__ import annotations

import importlib

import pytest


@pytest.mark.parametrize(
    "module", ["claudeloop", "codexloop", "qwenloop", "gh", "bootstrap", "runners"]
)
def test_facade_imports(module: str) -> None:
    facade = importlib.import_module(f"vibey.bootstrap.{module}.package_facade")
    assert facade.__name__ == f"vibey.bootstrap.{module}.package_facade"


def test_gh_facade_reexports_config_loader() -> None:
    from vibey.bootstrap.gh import package_facade
    from vibey.infrastructure.gh.config import GhConfig, load_config

    assert package_facade.GhConfig is GhConfig
    assert package_facade.load_config is load_config
    assert set(package_facade.__all__) == {"GhConfig", "__version__", "load_config"}
    assert package_facade.__version__


@pytest.mark.parametrize("module", ["claudeloop", "codexloop", "qwenloop"])
def test_runner_facades_carry_a_version(module: str) -> None:
    facade = importlib.import_module(f"vibey.bootstrap.{module}.package_facade")
    assert facade.__version__.count(".") == 2
