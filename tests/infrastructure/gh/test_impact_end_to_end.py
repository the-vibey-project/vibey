# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The whole thing, for real: a tiny package, a real git history, a real instrumented run.

Two modules and three tests in a temporary repository. `vibey-gh test-impact build` runs the
suite once under `pytest --cov --cov-context=test`; one module is then edited, and the
selection must be exactly the tests that execute it, and `cover-changed` must name the new
branch nothing covers, and go quiet once a test covers it.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.infrastructure.gh.test_impact_git import git, write
from vibey.cli.gh.services.cli import Cli

FILES = {
    "pyproject.toml": (
        "[tool.pytest.ini_options]\n"
        'testpaths = ["tests"]\n'
        'pythonpath = ["src"]\n'
        "[tool.coverage.run]\n"
        'source = ["src/pkg"]\n'
        "branch = true\n"
        "parallel = true\n"
    ),
    ".gitignore": ".vibey/\n.coverage*\n__pycache__/\n",
    "src/pkg/__init__.py": "",
    "src/pkg/alpha.py": "def a(x):\n    return x + 1\n",
    "src/pkg/beta.py": "def b(x):\n    return x * 2\n",
    "tests/test_alpha.py": "from pkg.alpha import a\n\n\ndef test_a():\n    assert a(1) == 2\n",
    "tests/test_beta.py": "from pkg.beta import b\n\n\ndef test_b():\n    assert b(2) == 4\n",
    "tests/test_both.py": (
        "from pkg.alpha import a\nfrom pkg.beta import b\n\n\n"
        "def test_both():\n    assert a(b(1)) == 3\n"
    ),
}


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # The outer run is itself measured; none of its coverage or git state may reach the inner one.
    for name in [k for k in os.environ if k.startswith(("COV_CORE", "COVERAGE", "GIT_"))]:
        monkeypatch.delenv(name)
    git(tmp_path, "init", "-q", "-b", "main")
    for name, text in FILES.items():
        write(tmp_path, name, text)
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    status = Cli.main(list(argv))
    captured = capsys.readouterr()
    return status, captured.out, captured.err


def test_build_select_and_cover_changed_on_a_real_package(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    checkout = ["--checkout", str(repo)]

    # build: one instrumented run, one map, carrying the commit it was built from
    status, out, err = run(capsys, "test-impact", "build", *checkout)
    assert status == 0, err
    mapped = json.loads((repo / ".vibey" / "test-impact.json").read_text(encoding="utf-8"))
    assert mapped["commit"] == git(repo, "rev-parse", "HEAD") and mapped["dirty"] is False
    assert mapped["sources"]["src/pkg/alpha.py"] == ["tests/test_alpha.py", "tests/test_both.py"]
    assert mapped["sources"]["src/pkg/beta.py"] == ["tests/test_beta.py", "tests/test_both.py"]
    assert not (repo / ".vibey" / "test-impact-build").exists()

    # edit one module: exactly the tests that execute it, and no others
    write(
        repo,
        "src/pkg/alpha.py",
        "def a(x):\n    if x > 100:\n        return -1\n    return x + 1\n",
    )
    status, out, _ = run(capsys, "test-impact", "select", *checkout, "--base", "HEAD", "--json")
    chosen = json.loads(out)
    assert status == 0 and chosen["full"] is False
    assert chosen["tests"] == ["tests/test_alpha.py", "tests/test_both.py"]
    assert chosen["changed"] == ["src/pkg/alpha.py"]

    # cover-changed: the new branch is reported, by file, line and branch
    status, out, _ = run(capsys, "cover-changed", *checkout, "--base", "HEAD")
    assert status == 1
    assert out.splitlines()[:2] == [
        "src/pkg/alpha.py:3  uncovered (line not executed)",
        "src/pkg/alpha.py:2  uncovered (branch to line 3 not taken)",
    ]
    assert "2 uncovered of 2 changed lines and 2 branches in 1 files (2 test files)" in out

    # --data: judge the changed lines against a coverage run that already happened (the full
    # suite's), running no tests again; the same lines are reported
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--cov",
            "--cov-branch",
            "--cov-report=",
        ],
        cwd=repo,
        env={**os.environ, "COVERAGE_FILE": str(repo / ".coverage.full")},
        check=True,
        capture_output=True,
    )
    status, out, _ = run(
        capsys, "cover-changed", *checkout, "--base", "HEAD", "--data", ".coverage.full"
    )
    assert status == 1
    assert out.splitlines()[0] == "src/pkg/alpha.py:3  uncovered (line not executed)"
    status, out, _ = run(
        capsys, "cover-changed", *checkout, "--base", "HEAD", "--data", ".coverage.none"
    )
    assert status == 2 and ".coverage.none" in out

    # a test that takes the branch: the changed test file selects itself and the report goes quiet
    write(
        repo,
        "tests/test_alpha.py",
        "from pkg.alpha import a\n\n\ndef test_a():\n    assert a(1) == 2\n\n\n"
        "def test_big():\n    assert a(200) == -1\n",
    )
    status, out, _ = run(capsys, "cover-changed", *checkout, "--base", "HEAD", "--json")
    report = json.loads(out)
    assert status == 0 and report["ok"] is True and report["uncovered"] == []
    assert report["selection"]["tests"] == ["tests/test_alpha.py", "tests/test_both.py"]

    # the editor-hook form: only the files named, only the tests mapped to them
    status, out, _ = run(
        capsys, "cover-changed", *checkout, "--base", "HEAD", "--files", "src/pkg/alpha.py"
    )
    assert status == 0 and "ok: 2 changed lines and 2 branches in 1 files covered" in out

    # a doubt is the full suite: a changed pyproject, and no map at all
    git(repo, "checkout", "-q", "--", "src", "tests")
    write(repo, "pyproject.toml", FILES["pyproject.toml"] + "# touched\n")
    status, out, _ = run(capsys, "test-impact", "select", *checkout, "--base", "HEAD", "--json")
    assert json.loads(out)["full"] is True
    git(repo, "checkout", "-q", "--", "pyproject.toml")
    (repo / ".vibey" / "test-impact.json").unlink()
    status, out, err = run(capsys, "test-impact", "select", *checkout, "--base", "HEAD")
    assert (status, out) == (0, "FULL\n") and "no map at" in err
