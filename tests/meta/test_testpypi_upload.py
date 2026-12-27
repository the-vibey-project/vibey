# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a develop build uploads to TestPyPI is declared, and PyPI keeps both files.

TestPyPI refuses uploads once the project passes its 10 GB limit (#2707), and a rehearsal build
is installed from its wheel. `packaging/channels.toml` says whether the sdist goes up too.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = yaml.safe_load((REPO / ".github/workflows/vibey-engine.yml").read_text(encoding="utf-8"))
CHANNELS = REPO / "packaging/channels.toml"


def _step(job: str, name: str) -> dict[str, Any]:
    (found,) = [s for s in WORKFLOW["jobs"][job]["steps"] if s.get("name") == name]
    return dict(found)


def _declared_output(cwd: Path) -> str:
    """The build job's own reader of the declaration, run as the job runs it, in `cwd`."""
    script = _step("build", "Read what TestPyPI is sent")["run"]
    (body,) = re.findall(r"<<'PY'[^\n]*\n(.*?)\nPY", script, re.DOTALL)
    return subprocess.run(  # noqa: S603 -- this interpreter and the workflow's own script
        [sys.executable, "-c", body], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def test_this_repository_sends_testpypi_the_wheel_only() -> None:
    declared = tomllib.loads(CHANNELS.read_text(encoding="utf-8"))["channel"]
    (entry,) = [c for c in declared if c["name"] == "testpypi"]
    assert entry["options"]["upload_sdist"] == "false"
    assert _declared_output(REPO) == "sdist=false"


def test_an_undeclared_channel_is_sent_both_files(tmp_path: Path) -> None:
    (tmp_path / "packaging").mkdir()
    (tmp_path / "packaging/channels.toml").write_text('[[channel]]\nname = "testpypi"\n')
    assert _declared_output(tmp_path) == "sdist=true"


def test_the_testpypi_job_drops_the_sdist_before_it_publishes(tmp_path: Path) -> None:
    build = WORKFLOW["jobs"]["build"]
    assert build["outputs"]["testpypi_sdist"] == "${{ steps.rehearsal.outputs.sdist }}"
    drop = _step("testpypi", "Leave the sdist off TestPyPI")
    assert drop["if"] == "needs.build.outputs.testpypi_sdist == 'false'"
    steps = WORKFLOW["jobs"]["testpypi"]["steps"]
    publish = next(i for i, s in enumerate(steps) if "gh-action-pypi-publish" in s.get("uses", ""))
    assert [s.get("name") for s in steps].index(drop["name"]) < publish

    dist = tmp_path / "dist"
    dist.mkdir()
    for name in ("vibey_engine-1-py3-none-any.whl", "vibey_engine-1.tar.gz"):
        (dist / name).touch()
    subprocess.run(  # noqa: S603 -- the workflow's own one-line script
        ["/bin/bash", "-euo", "pipefail", "-c", drop["run"]],
        cwd=tmp_path,
        env=dict(os.environ),
        check=True,
    )
    assert [p.name for p in dist.iterdir()] == ["vibey_engine-1-py3-none-any.whl"]


def test_the_release_to_pypi_keeps_the_sdist() -> None:
    assert not any("tar.gz" in s.get("run", "") for s in WORKFLOW["jobs"]["pypi"]["steps"])
