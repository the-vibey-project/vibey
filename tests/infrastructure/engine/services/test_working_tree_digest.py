# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The digest of the tree a test run reads (#451, 8.e, ADR-0045 section 5)."""

import hashlib
import os
import subprocess
from pathlib import Path

import pytest

from tests.fakes import process as fake_process
from vibey.infrastructure.engine.models import command_result, working_tree_digest_error
from vibey.infrastructure.engine.services import working_tree_digest as wd
from vibey.infrastructure.engine.services.interfaces import working_tree_digest_interface


class ScratchRepo:
    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Scratch")
        self.git("config", "user.email", "scratch@example.test")
        self.write("tracked.txt", "one\n")
        self.write(".gitignore", "*.ignored\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: start")

    def git(self, *args: str, extra: dict[str, str] | None = None) -> str:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env |= {"GIT_CONFIG_NOSYSTEM": "1", **(extra or {})}
        done = subprocess.run(
            ["git", "-C", str(self.root), *args],
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
        return done.stdout

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


@pytest.fixture
def repo(tmp_path: Path) -> ScratchRepo:
    return ScratchRepo(tmp_path / "repo")


async def _digest(repo: ScratchRepo) -> str:
    return await wd.WorkingTreeDigest().digest(repo.root)


async def test_same_tree_same_digest(repo: ScratchRepo) -> None:
    first = await _digest(repo)
    assert first.startswith("wt1:")
    assert await _digest(repo) == first
    assert await wd.WorkingTreeDigest().digest(repo.root / ".") == first


async def test_modified_tracked_file_changes_the_digest(repo: ScratchRepo) -> None:
    first = await _digest(repo)
    repo.write("tracked.txt", "two\n")
    assert await _digest(repo) != first


async def test_untracked_file_changes_it_and_an_ignored_file_does_not(repo: ScratchRepo) -> None:
    first = await _digest(repo)
    repo.write("x.ignored", "noise\n")
    assert await _digest(repo) == first
    repo.write("new_test.py", "assert True\n")
    assert await _digest(repo) != first


async def test_deleted_file_changes_the_digest(repo: ScratchRepo) -> None:
    first = await _digest(repo)
    (repo.root / "tracked.txt").unlink()
    assert await _digest(repo) != first


async def test_executable_bit_changes_the_digest(repo: ScratchRepo) -> None:
    repo.write("new.sh", "echo\n")
    first = await _digest(repo)
    (repo.root / "new.sh").chmod(0o755)
    assert await _digest(repo) != first


async def test_symlink_target_changes_the_digest(repo: ScratchRepo) -> None:
    link = repo.root / "link"
    link.symlink_to("tracked.txt")
    first = await _digest(repo)
    link.unlink()
    link.symlink_to(".gitignore")
    assert await _digest(repo) != first


async def test_excluded_path_does_not_change_the_digest(repo: ScratchRepo) -> None:
    first = await _digest(repo)
    repo.write(".hypothesis/examples/a", "x\n")
    assert await _digest(repo) == first
    assert await wd.WorkingTreeDigest(exclude=()).digest(repo.root) != first


async def test_a_nested_repository_is_skipped(repo: ScratchRepo) -> None:
    first = await _digest(repo)
    ScratchRepo(repo.root / "nested")
    assert await _digest(repo) == first


async def test_digest_matches_git_add_all_view(repo: ScratchRepo, tmp_path: Path) -> None:
    repo.write("tracked.txt", "changed\n")
    repo.write("sub/new.txt", "new\n")
    repo.write("run.sh", "echo\n")
    (repo.root / "run.sh").chmod(0o755)
    (repo.root / "link").symlink_to("tracked.txt")
    digest = await wd.WorkingTreeDigest(batch_size=1).digest(repo.root)
    index = {"GIT_INDEX_FILE": str(tmp_path / "scratch-index")}
    repo.git("read-tree", "HEAD", extra=index)
    repo.git("add", "-A", extra=index)
    lines = []
    for record in repo.git("ls-files", "-s", "-z", extra=index).split("\0"):
        if not record:
            continue
        meta, path = record.split("\t", 1)
        mode, blob, _ = meta.split(" ")
        if mode == "120000":
            blob = "link:" + hashlib.sha256(os.readlink(repo.root / path).encode()).hexdigest()
        lines.append(f"{mode} {blob}\t{path}")
    assert digest == "wt1:" + hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest()


async def test_a_conflicted_tree_digests_its_stages(repo: ScratchRepo) -> None:
    repo.git("checkout", "-q", "-b", "other")
    repo.write("tracked.txt", "theirs\n")
    repo.git("commit", "-q", "-am", "chore: theirs")
    repo.git("checkout", "-q", "main")
    repo.write("tracked.txt", "ours\n")
    repo.git("commit", "-q", "-am", "chore: ours")
    clean = await _digest(repo)
    with pytest.raises(subprocess.CalledProcessError):
        repo.git("merge", "other")
    assert await _digest(repo) != clean


async def test_outside_a_work_tree_is_untracked_and_unique(tmp_path: Path) -> None:
    digest = wd.WorkingTreeDigest()
    first = await digest.digest(tmp_path)
    assert first.startswith("untracked:")
    assert await digest.digest(tmp_path) != first


async def test_callers_git_dir_is_ignored(
    repo: ScratchRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = await _digest(repo)
    other = ScratchRepo(tmp_path / "other")
    other.write("elsewhere.txt", "y\n")
    monkeypatch.setenv("GIT_DIR", str(other.root / ".git"))
    assert await _digest(repo) == first


async def test_git_failure_raises(tmp_path: Path) -> None:
    executor = fake_process.ScriptedCommandExecutor(
        {
            (
                "git",
                "-C",
                str(tmp_path),
                "rev-parse",
                "--show-toplevel",
            ): command_result.CommandResult(0, f"{tmp_path}\n", "")
        }
    )
    with pytest.raises(working_tree_digest_error.WorkingTreeDigestError, match="not found"):
        await wd.WorkingTreeDigest(executor).digest(tmp_path)


def test_digest_satisfies_its_interface() -> None:
    assert isinstance(
        wd.WorkingTreeDigest(), working_tree_digest_interface.WorkingTreeDigestInterface
    )
