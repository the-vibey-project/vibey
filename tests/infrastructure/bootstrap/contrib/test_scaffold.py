# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Scaffold CLI tests."""

from __future__ import annotations

from pathlib import Path

from vibey.infrastructure.bootstrap.services.scaffold import Scaffold


def test_list_templates_includes_helm() -> None:
    names = Scaffold.list_templates()
    assert any(n.startswith("helm/") for n in names)


def test_scaffold_substitutes_vars(tmp_path: Path) -> None:
    dest = Scaffold.scaffold(
        "helm/worker/Chart.yaml.template",
        tmp_path,
        {"app_name": "my-worker"},
    )
    assert dest.read_text().count("my-worker") >= 1


def test_main_version() -> None:
    assert Scaffold.main(["version"]) == 0


def test_main_azbootstrap_alias_warns_once_and_delegates(capsys) -> None:
    from vibey.infrastructure.bootstrap.services.scaffold import Scaffold

    Scaffold._ALIAS_WARNED = False
    try:
        assert Scaffold.main_azbootstrap(["version"]) == 0
        assert Scaffold.main_azbootstrap(["version"]) == 0
    finally:
        Scaffold._ALIAS_WARNED = False
    captured = capsys.readouterr()
    assert captured.err.count("deprecated alias") == 1
    assert "vibey-bootstrap" in captured.err
