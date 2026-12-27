# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The suite never writes to the repository whose git hook started it.

From a linked worktree git exports `GIT_DIR` to its `pre-commit` and `pre-push` hooks, and
`GIT_DIR` outranks a child's working directory. A test that ran `git config` in `tmp_path`
therefore wrote the developer's shared `.git/config`, and every later commit in every
worktree of that clone was authored by the test.
"""

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
# A test that configures an identity, adds and commits: everything a leak can damage.
_WRITING_TEST = (
    "tests/meta/test_paper_evidence.py"
    "::test_paper_evidence_reports_zero_variance_for_one_active_day"
)


class _DecoyRepository:
    """A disposable repository with a linked worktree, standing in for the developer's clone."""

    def __init__(self, root: Path) -> None:
        self._main = root / "main"
        self._environment = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self._main.mkdir()
        self._git("init", "-q")
        identity = ("-c", "user.name=Decoy", "-c", "user.email=decoy@example.invalid")
        self._git(*identity, "commit", "-q", "--allow-empty", "-m", "test: decoy root")
        self._git("worktree", "add", "-q", str(root / "linked"), "-b", "linked")
        self.git_dir = self._main / ".git" / "worktrees" / "linked"

    def _git(self, *args: str) -> str:
        return subprocess.run(
            ["git", *args],
            cwd=self._main,
            env=self._environment,
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def state(self) -> tuple[str, str]:
        """The shared config and every ref: what a leaked `config` or `commit` would change."""
        config = (self._main / ".git" / "config").read_text(encoding="utf-8")
        return config, self._git("for-each-ref")


def test_a_hooks_git_dir_does_not_reach_the_tests(tmp_path: Path) -> None:
    decoy = _DecoyRepository(tmp_path)
    before = decoy.state()
    # A second pytest must not take this worker's identity: the root conftest names its
    # database after these, and drops a database of that name before creating it.
    environment = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_XDIST_")}
    environment["GIT_DIR"] = str(decoy.git_dir)
    environment["VIBEY_TEST_REAP"] = "0"

    child = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-n", "0", "-p", "no:cacheprovider", _WRITING_TEST],
        cwd=REPO,
        env=environment,
        check=False,
        capture_output=True,
        text=True,
    )

    assert decoy.state() == before, child.stdout + child.stderr
    assert child.returncode == 0, child.stdout + child.stderr
