# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""DB migrations tests."""

from __future__ import annotations

from pathlib import Path

from vibey.infrastructure.bootstrap.repositories.migrations import Migrations


def test_write_env_py(tmp_path: Path) -> None:
    path = Migrations.write_env_py(tmp_path)
    assert path.exists()
    assert "DATABASE_URL" in path.read_text()


def test_env_template_nonempty() -> None:
    assert "run_migrations_online" in Migrations.ENV_PY_TEMPLATE
