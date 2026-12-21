# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Packaging contract: version, typing marker, and installable metadata."""

from __future__ import annotations

from pathlib import Path

from packaging.version import Version

import vibey.bootstrap
import vibey.bootstrap.codexloop
import vibey.bootstrap.codexloop.package_facade

_ROOT = Path(__file__).resolve().parents[1]


def test_dunder_version_is_pep_440() -> None:

    Version(vibey.bootstrap.codexloop.package_facade.__version__)


def test_py_typed_marker_exists() -> None:
    marker = _ROOT / "src" / "codexloop" / "py.typed"
    assert marker.is_file(), f"expected PEP 561 marker at {marker}"


def test_installed_distribution_version_resolves() -> None:
    from importlib.metadata import version

    assert version("codexloop") == vibey.bootstrap.codexloop.package_facade.__version__
