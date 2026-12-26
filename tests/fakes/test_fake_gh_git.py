# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The scripted git runner answers and records."""

from __future__ import annotations

import subprocess
from pathlib import Path

from tests.fakes.gh_git import ScriptedGitRunner
from vibey.infrastructure.gh.services.subprocess_git_runner import SubprocessGitRunner


def test_the_scripted_runner_answers_and_records(tmp_path: Path) -> None:
    runner = ScriptedGitRunner(lambda argv: subprocess.CompletedProcess(argv, 1, "", "no"))

    assert runner.run(["status"], cwd=tmp_path).returncode == 1
    assert ScriptedGitRunner().run(["status"], cwd=tmp_path).returncode == 0
    assert runner.calls == [(["git", "status"], tmp_path)]


def test_the_production_runner_returns_a_failure_rather_than_raising(tmp_path: Path) -> None:
    run = SubprocessGitRunner().run(["rev-parse", "--is-inside-work-tree"], cwd=tmp_path)

    assert run.returncode != 0
