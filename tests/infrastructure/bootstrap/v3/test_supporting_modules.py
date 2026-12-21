# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Email, documentdb, migrations, scaffold — exhaustive tests."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from vibey.infrastructure.bootstrap.repositories.migrations import Migrations
from vibey.infrastructure.bootstrap.services.scaffold import Scaffold


def test_acs_sender_callable_for_outbox(monkeypatch) -> None:
    pytest.importorskip("azure.communication.email")
    monkeypatch.setenv("ACS_CONNECTION_STRING", "endpoint=https://x/;accesskey=y")
    monkeypatch.setenv("ACS_SENDER_ADDRESS", "sender@test.com")
    from vibey.infrastructure.bootstrap.services.acs_email_sender import AcsEmailSender

    poller = MagicMock()
    poller.result.return_value = MagicMock(id="m1")
    client = MagicMock()
    client.begin_send.return_value = poller
    sender = AcsEmailSender()
    with patch.object(sender, "_get_client", return_value=client):
        sender({"to_recipients": ["a@b.com"], "subject": "s", "html_body": "b"})
    client.begin_send.assert_called_once()


def test_documentdb_client_from_env(monkeypatch) -> None:
    pytest.importorskip("pymongo")
    monkeypatch.setenv("NOSQL_URI", "mongodb://localhost:27017")
    from vibey.infrastructure.bootstrap.services.documentdb import Documentdb

    client = Documentdb.mongo_client_from_env()
    assert client.close() is None


def test_migrations_write_and_template() -> None:
    assert "run_migrations_online" in Migrations.ENV_PY_TEMPLATE


def test_migrations_upgrade_mocked(tmp_path: Path) -> None:
    pytest.importorskip("alembic")
    ini = tmp_path / "alembic.ini"
    ini.write_text("[alembic]\nscript_location = .\n", encoding="utf-8")
    with patch("alembic.command.upgrade") as upgrade:
        from vibey.infrastructure.bootstrap.repositories.migrations import Migrations

        Migrations.upgrade_to_head(alembic_ini=ini)
        upgrade.assert_called_once()


def test_scaffold_all_templates_listed() -> None:
    names = Scaffold.list_templates()
    for prefix in ("terraform/", "bicep/", "helm/", "gitops/", "cicd/", "policy/"):
        assert any(n.startswith(prefix) for n in names), f"missing {prefix}"


def test_scaffold_cli_version_and_scaffold(tmp_path: Path) -> None:
    assert Scaffold.main(["version"]) == 0
    dest = Scaffold.scaffold("helm/worker/Chart.yaml.template", tmp_path, {"app_name": "worker"})
    assert "worker" in dest.read_text()


def test_scaffold_missing_template_raises() -> None:
    with pytest.raises(FileNotFoundError):
        Scaffold.scaffold("does/not/exist.template", Path("."), {})
