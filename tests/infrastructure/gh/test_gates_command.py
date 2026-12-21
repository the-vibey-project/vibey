# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh gates`: which level an event earns (for CI), and what a level holds (for people)."""

from __future__ import annotations

from pathlib import Path

import pytest

from vibey.cli.gh.services.cli import Cli

REPO = Path(__file__).resolve().parents[3]


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    status = Cli.main(["gates", *argv, "--checkout", str(REPO)])
    captured = capsys.readouterr()
    return status, captured.out, captured.err


@pytest.mark.parametrize(
    ("base_ref", "level"),
    [("feat/x", "feature"), ("develop", "integration"), ("main", "release"), ("", "release")],
)
def test_level_prints_github_output_lines(
    capsys: pytest.CaptureFixture[str], base_ref: str, level: str
) -> None:
    status, out, _ = run(capsys, "level", "--event", "pull_request", "--base-ref", base_ref)
    assert status == 0
    lines = out.splitlines()
    assert f"level={level}" in lines
    assert 'test_shards=["1/4","2/4","3/4","4/4"]' in lines
    assert 'compat_shards=["1/3","2/3","3/3"]' in lines


def test_list_shows_every_level_with_what_it_adds(capsys: pytest.CaptureFixture[str]) -> None:
    status, out, _ = run(capsys, "list")
    assert status == 0
    assert out.index("commit:") < out.index("push:") < out.index("release:")
    assert "ruff-check" in out


def test_list_one_level_names_all_it_runs(capsys: pytest.CaptureFixture[str]) -> None:
    status, out, _ = run(capsys, "list", "--level", "push")
    assert status == 0
    assert {"ruff-check", "affected-tests"} <= set(out.split())


def test_an_unknown_level_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    status, _, err = run(capsys, "list", "--level", "nope")
    assert status == 2 and "nope" in err


def test_an_unusable_declaration_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / ".vibey-gh.toml").write_text("", encoding="utf-8")
    status = Cli.main(["gates", "list", "--checkout", str(tmp_path)])
    assert status == 2 and "[gates]" in capsys.readouterr().err
