# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Packaging contract: version, typing marker, and installable metadata."""

from __future__ import annotations

from pathlib import Path

from packaging.version import Version

from vibey.domain.engine.models.vibey_version import VibeyVersion

_ROOT = Path(__file__).resolve().parents[3]


def test_dunder_version_is_pep_440() -> None:

    assert str(Version(VibeyVersion.CURRENT))


def test_py_typed_marker_exists() -> None:
    marker = _ROOT / "src" / "vibey" / "py.typed"
    assert marker.is_file(), f"expected PEP 561 marker at {marker}"


def test_installed_distribution_version_resolves() -> None:
    from importlib.metadata import version

    from vibey.domain.engine.models.vibey_version import VibeyVersion

    assert version("vibey-engine") == VibeyVersion.CURRENT
