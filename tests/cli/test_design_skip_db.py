# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey design skip` against PostgreSQL: one transaction, or nothing."""

import asyncio
import json
from pathlib import Path
from uuid import UUID

import pytest
from typer.testing import CliRunner

from tests.cli.test_config_refresh_cli import _a_fresh_schema, _sql
from vibey.cli.engine.controllers.main import Main

__all__ = ["_a_fresh_schema"]

pytestmark = pytest.mark.integration


def _run(*args: str):  # type: ignore[no-untyped-def]
    return CliRunner().invoke(Main.app, list(args))


def _new(repo: Path) -> UUID:
    result = _run("new", "w", "--repo", str(repo), "--ignore-sabbath", "--intake", "Add a flag")
    assert result.exit_code == 0, result.output
    return UUID(result.stdout.splitlines()[0].removeprefix("project "))


def test_the_skip_cancels_withdraws_moves_and_queues_together(tmp_path: Path) -> None:
    pid = _new(tmp_path)

    result = _run("design", "skip", str(pid), "--ignore-sabbath", "--check", "make test")

    assert result.exit_code == 0, result.output
    (project,) = asyncio.run(_sql("SELECT phase FROM project"))
    jobs = asyncio.run(_sql("SELECT kind, state, payload FROM job ORDER BY created_at"))
    events = asyncio.run(_sql("SELECT kind FROM event"))
    assert project["phase"] == "build"
    assert [(j["kind"], j["state"]) for j in jobs] == [
        ("design.interview", "cancelled"),
        ("build.decompose", "ready"),
    ]
    assert json.loads(jobs[1]["payload"])["direct"]["checks"] == ["make test"]
    assert {"VisualDesignDeclined", "PhaseTransitioned"} <= {e["kind"] for e in events}


def test_a_leased_design_job_refuses_and_changes_nothing(tmp_path: Path) -> None:
    pid = _new(tmp_path)
    asyncio.run(
        _sql(
            "UPDATE job SET state = 'leased', lease_owner = 'w', "
            "lease_expires_at = now() + interval '1 minute'"
        )
    )

    result = _run("design", "skip", str(pid), "--ignore-sabbath")

    assert result.exit_code != 0 and "vibey recover" in result.output, result.output
    (project,) = asyncio.run(_sql("SELECT phase FROM project"))
    assert project["phase"] == "design"
