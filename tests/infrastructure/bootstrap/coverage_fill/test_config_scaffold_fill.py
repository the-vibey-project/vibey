# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`refresh_setting`, the enhanced config repository, and the scaffold CLI.

The common thread is precedence: a value already in ``os.environ`` — typically a local
override — must survive a Key Vault load, and a config source that goes away must not
take the process with it.
"""

from __future__ import annotations

import logging
import os
import sys

import pytest

from vibey.bootstrap.bootstrap.services.package_facade import PackageFacade
from vibey.infrastructure.bootstrap.repositories.enhanced_config_repository import (
    EnhancedConfigRepository,
)
from vibey.infrastructure.bootstrap.services.scaffold import Scaffold

# ═══════════════════════════════════════════════════════ refresh_setting


def test_refreshing_no_names_does_nothing():
    assert PackageFacade.refresh_setting() is None


def test_refreshing_without_a_bootstrap_module_is_a_debug_no_op(monkeypatch, caplog):
    monkeypatch.setitem(
        sys.modules, "vibey.infrastructure.bootstrap.services.application_bootstrap", None
    )
    with caplog.at_level(logging.DEBUG, logger="vibey.bootstrap.bootstrap.services.package_facade"):
        PackageFacade.refresh_setting("LOG_LEVEL")
    assert "bootstrap module unavailable" in caplog.text


class Values:
    """A cached configuration repository; a value that is an exception is raised."""

    def __init__(self, values: dict[str, object]) -> None:
        self.values = values

    def get_value(self, name: str) -> object:
        value = self.values.get(name)
        if isinstance(value, Exception):
            raise value
        return value


def test_refreshed_values_land_in_the_environment(monkeypatch, caplog):
    repo = Values({"GOOD": "yes", "BROKEN": RuntimeError("App Config is unreachable")})
    monkeypatch.delenv("GOOD", raising=False)

    with caplog.at_level(
        logging.WARNING, logger="vibey.bootstrap.bootstrap.services.package_facade"
    ):
        PackageFacade.refresh_setting(
            "GOOD",
            "ABSENT",
            "BROKEN",
            "",
            None,  # type: ignore[arg-type]
            last_repo=lambda: repo,
        )

    assert os.environ["GOOD"] == "yes"
    assert "ABSENT" not in os.environ
    assert "failed to read BROKEN" in caplog.text
    del os.environ["GOOD"]


def test_refreshing_before_initialisation_is_a_debug_no_op(caplog):
    with caplog.at_level(logging.DEBUG, logger="vibey.bootstrap.bootstrap.services.package_facade"):
        PackageFacade.refresh_setting("LOG_LEVEL", last_repo=lambda: None)
    assert "no cached repo" in caplog.text


# ══════════════════════════════════════════ enhanced config repository


@pytest.fixture
def repo() -> EnhancedConfigRepository:
    return EnhancedConfigRepository(app_config_connection_string=None)


def test_a_local_environment_value_survives_a_key_vault_load(repo, monkeypatch, caplog):
    monkeypatch.setenv("SHARED_KEY", "local override")
    repo.secrets_repository = Secrets({"SHARED_KEY": "from key vault", "NEW_KEY": "from key vault"})

    with caplog.at_level(logging.DEBUG):
        repo.load_to_environ()

    assert os.environ["SHARED_KEY"] == "local override"
    assert os.environ["NEW_KEY"] == "from key vault"
    del os.environ["NEW_KEY"]


class Secrets:
    """A secrets repository that answers `listing`, or raises it."""

    def __init__(self, listing: dict[str, str] | Exception) -> None:
        self.listing = listing
        self.cleared = 0

    def list_secrets(self) -> dict[str, str]:
        if isinstance(self.listing, Exception):
            raise self.listing
        return dict(self.listing)

    def is_available(self) -> bool:
        return True

    def get_secret(self, name: str) -> str | None:
        return self.list_secrets().get(name)

    def clear_cache(self) -> None:
        self.cleared += 1


class BrokenProvider:
    def refresh(self) -> None:
        raise RuntimeError("App Configuration is unreachable")

    def __iter__(self):
        raise RuntimeError("provider is closed")


def test_a_provider_that_cannot_refresh_does_not_break_the_refresh(repo, caplog):
    repo._config_provider = BrokenProvider()
    secrets = Secrets({})
    repo.secrets_repository = secrets

    with caplog.at_level(logging.ERROR):
        repo.refresh()

    assert "Failed to refresh App Configuration provider" in caplog.text
    assert secrets.cleared == 1


def test_metrics_report_zero_rather_than_failing_when_a_source_misbehaves(repo):
    repo._config_provider = BrokenProvider()
    repo.secrets_repository = Secrets(RuntimeError("vault is unreachable"))

    metrics = repo.get_repository_metrics()
    assert metrics["app_config_count"] == 0
    assert metrics["secrets_count"] == 0


def test_metrics_report_zero_when_there_are_no_sources_at_all(repo):
    metrics = repo.get_repository_metrics()
    assert metrics["app_config_count"] == 0
    assert metrics["secrets_count"] == 0


def test_key_vault_is_unavailable_when_there_is_no_secrets_repository(repo):
    assert repo.is_key_vault_available() is False


# ═══════════════════════════════════════════════════════════ scaffold CLI


def test_no_templates_directory_means_no_templates(tmp_path):
    assert Scaffold.list_templates(tmp_path / "absent") == []


def test_a_template_can_be_named_by_its_basename_alone(tmp_path):
    root = tmp_path / "templates" / "helm" / "worker"
    root.mkdir(parents=True)
    (root / "Chart.yaml.template").write_text("name: {{ APP }}\n")

    dest = Scaffold.scaffold(
        "Chart.yaml.template", tmp_path / "out", {"APP": "billing"}, tmp_path / "templates"
    )
    assert dest.name == "Chart.yaml"
    assert dest.read_text() == "name: billing\n"


def test_an_ambiguous_or_absent_template_is_an_error(tmp_path):
    (tmp_path / "templates").mkdir()
    with pytest.raises(FileNotFoundError, match="template not found"):
        Scaffold.scaffold("nope.template", tmp_path / "out", {}, tmp_path / "templates")


def test_the_cli_scaffolds_with_substitutions(tmp_path, capsys):
    root = tmp_path / "templates"
    root.mkdir()
    (root / "app.yaml.template").write_text("name: {{APP}} env: {{ ENV }}\n")
    code = Scaffold.main(
        [
            "scaffold",
            "app.yaml.template",
            "--out",
            str(tmp_path / "out"),
            "--var",
            "APP=billing",
            "--var",
            "ENV=prod",
            "--var",
            "=ignored",
        ],
        templates_root=root,
    )
    assert code == 0
    assert "scaffolded" in capsys.readouterr().out
    assert (tmp_path / "out" / "app.yaml").read_text() == "name: billing env: prod\n"


def test_the_cli_with_no_command_prints_help_and_fails(capsys):
    assert Scaffold.main([]) == 1
    assert "usage:" in capsys.readouterr().out


@pytest.fixture
def unwarned_alias():
    """The once-per-process warning flag, as a fresh process has it."""
    warned = Scaffold._ALIAS_WARNED
    Scaffold._ALIAS_WARNED = False
    yield
    Scaffold._ALIAS_WARNED = warned


def test_the_deprecated_alias_warns_once_then_delegates(capsys, unwarned_alias):
    assert Scaffold.main_azbootstrap(["version"]) == 0
    first = capsys.readouterr()
    assert "deprecated alias" in first.err

    assert Scaffold.main_azbootstrap(["version"]) == 0
    assert "deprecated alias" not in capsys.readouterr().err
