# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A save point honours the repository's `commit-msg` hook, and no other commit hook."""

from __future__ import annotations

import subprocess
from pathlib import Path

from vibey.infrastructure.claudeloop.repositories.git_save_point_store import GitSavePointStore


def _repo(tmp_path: Path, hook: str) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    for args in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
        subprocess.run(["git", *args], cwd=repo, check=True)
    for name, body in (("commit-msg", hook), ("pre-commit", "#!/bin/sh\nexit 1\n")):
        path = repo / ".git" / "hooks" / name
        path.write_text(body, encoding="utf-8")
        path.chmod(0o755)
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    return repo


def _message(repo: Path) -> str:
    return subprocess.run(
        ["git", "log", "-1", "--format=%B"], cwd=repo, check=True, capture_output=True, text=True
    ).stdout


def test_the_message_hook_runs_and_the_slow_gates_do_not(tmp_path: Path) -> None:
    repo = _repo(tmp_path, '#!/bin/sh\nprintf "\\nMade-With: hooked\\n" >> "$1"\n')

    point = GitSavePointStore(cwd=repo, index_path=tmp_path / "i").create(run_id="r", label="l")

    assert point is not None and point.committed
    assert "Made-With: hooked" in _message(repo)


def test_a_refusing_message_hook_does_not_lose_the_save_point(tmp_path: Path) -> None:
    repo = _repo(tmp_path, "#!/bin/sh\nexit 1\n")

    point = GitSavePointStore(cwd=repo, index_path=tmp_path / "i").create(run_id="r", label="l")

    assert point is not None and point.committed
    assert _message(repo).startswith("chore(")
