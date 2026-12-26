# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`GitOriginReader`: the clone's origin, read from git's config file without running git (#810)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from vibey.infrastructure.gh.services.git_origin_reader import GitOriginReader

ORIGIN = '[core]\n\tbare\n[remote "origin"]\n\turl = git@github.com:o/r.git\n\tfetch = x\n'


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_the_origin_url_is_read_from_a_config_git_wrote(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "remote", "add", "origin", "https://github.com/o/r.git"],
        check=True,
    )
    below = tmp_path / "a" / "b"
    below.mkdir(parents=True)
    assert GitOriginReader().origin_url(below) == "https://github.com/o/r.git"


@pytest.mark.parametrize("commondir", ["../..\n", None])
def test_a_worktree_git_file_is_followed(commondir, tmp_path):
    common = tmp_path / "main" / ".git"
    gitdir = common / "worktrees" / "w"
    write(tmp_path / "w" / ".git", "gitdir: ../main/.git/worktrees/w\n")
    if commondir is None:
        write(gitdir / "config", ORIGIN)
    else:
        write(gitdir / "commondir", commondir)
        write(common / "config", ORIGIN)
    assert GitOriginReader().origin_url(tmp_path / "w") == "git@github.com:o/r.git"


@pytest.mark.parametrize(
    "files",
    [
        {},
        {".git": "not a pointer\n"},
        {".git": ""},
        {".git/config": '[remote "origin"\nurl'},
        {".git/config": "[core]\n\tbare = false\n"},
        {".git/config": '[remote "origin"]\n\turl\n'},
        {".git/HEAD": "ref: refs/heads/main\n"},
    ],
)
def test_a_missing_or_broken_config_reads_as_no_origin(files, tmp_path):
    for name, text in files.items():
        write(tmp_path / name, text)
    assert GitOriginReader().origin_url(tmp_path) == ""


def test_a_config_that_is_not_text_reads_as_no_origin(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_bytes(b"\xff\xfe")
    assert GitOriginReader().origin_url(tmp_path) == ""


@pytest.mark.parametrize(
    ("url", "host"),
    [
        ("https://github.com/o/r.git", "github.com"),
        ("ssh://git@GitLab.com:22/o/r", "gitlab.com"),
        ("git@bitbucket.org:o/r.git", "bitbucket.org"),
        ("GitHub.com:o/r.git", "github.com"),
        ("/local/path", ""),
        ("../sibling:name", ""),
        ("file:///srv/r.git", ""),
        ("", ""),
    ],
)
def test_the_host_is_taken_from_url_and_scp_forms(url, host):
    assert GitOriginReader().host_of(url) == host
