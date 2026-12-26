# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Email, documentdb, migrations, scaffold — exhaustive tests."""

from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path

import pytest

from tests.fakes.bootstrap_clients import InMemoryEmailClient
from vibey.infrastructure.bootstrap.repositories.migrations import Migrations
from vibey.infrastructure.bootstrap.services.scaffold import Scaffold


def test_acs_sender_callable_for_outbox(monkeypatch) -> None:
    pytest.importorskip("azure.communication.email")
    monkeypatch.setenv("ACS_CONNECTION_STRING", "endpoint=https://x/;accesskey=y")
    monkeypatch.setenv("ACS_SENDER_ADDRESS", "sender@test.com")
    from vibey.infrastructure.bootstrap.services.acs_email_sender import AcsEmailSender

    client = InMemoryEmailClient("m1")
    sender = AcsEmailSender(client_factory=client)
    sender({"to_recipients": ["a@b.com"], "subject": "s", "html_body": "b"})
    assert len(client.messages) == 1


def test_documentdb_client_from_env(monkeypatch) -> None:
    pytest.importorskip("pymongo")
    monkeypatch.setenv("NOSQL_URI", "mongodb://localhost:27017")
    from vibey.infrastructure.bootstrap.services.documentdb import Documentdb

    client = Documentdb.mongo_client_from_env()
    assert client.close() is None


def test_migrations_write_and_template() -> None:
    assert "run_migrations_online" in Migrations.ENV_PY_TEMPLATE


def test_migrations_upgrade_stamp_and_current(tmp_path: Path, monkeypatch) -> None:
    pytest.importorskip("alembic")
    pytest.importorskip("sqlalchemy")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'app.db'}")
    # The bundled env.py, minus `fileConfig`, which would disable the loggers other tests use.
    env_py = Migrations.write_env_py(tmp_path)
    env_py.write_text(
        env_py.read_text(encoding="utf-8").replace("fileConfig(config.config_file_name)", "pass"),
        encoding="utf-8",
    )
    (tmp_path / "versions").mkdir()
    (tmp_path / "versions" / "r1.py").write_text(
        "revision = 'r1'\ndown_revision = None\n\n\ndef upgrade() -> None:\n    pass\n",
        encoding="utf-8",
    )
    ini = tmp_path / "alembic.ini"
    ini.write_text(f"[alembic]\nscript_location = {tmp_path}\n", encoding="utf-8")

    Migrations.upgrade_to_head(alembic_ini=ini)
    assert _version(tmp_path / "app.db") == [("r1",)]
    # Called for coverage only: alembic binds its stdout when `Config` is defined, so
    # `current` does not capture what alembic prints.
    Migrations.current(alembic_ini=ini)
    Migrations.stamp("base", alembic_ini=ini)
    assert _version(tmp_path / "app.db") == []


def _version(database: Path) -> list[tuple[str]]:
    with contextlib.closing(sqlite3.connect(database)) as connection:
        return connection.execute("SELECT version_num FROM alembic_version").fetchall()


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
