# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Branch intake's script, run against stand-ins for `vibey-gh` and `gh` (#2710).

It asks the forge through `vibey-gh forge`, and falls back to `gh` only when the installed
tooling is too old to have those verbs.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.action import Action

# Records each call; `find` and `pr list` answer with $EXISTING. A release without the
# `forge` verbs exits 2 on them, as argparse does.
VIBEY_GH = """#!/bin/sh
if [ "$HAS_FORGE" != yes ]; then exit 2; fi
case "$*" in *--help*) exit 0 ;; esac
echo "vibey-gh $1 $2 $3" >> "$CALLS"
case "$3" in
  find) printf '%s' "$EXISTING" ;;
  create) printf '%s\\n' "$@" > "$ARGUMENTS" ;;
esac
"""

GH = """#!/bin/sh
echo "gh $1 $2" >> "$CALLS"
case "$2" in
  list) printf '%s' "$EXISTING" ;;
  create) printf '%s\\n' "$@" > "$ARGUMENTS" ;;
esac
"""


def _run(tmp_path: Path, *, has_forge: str, existing: str) -> tuple[list[str], list[str]]:
    rendered = Action.render_workflow(
        Action.WORKFLOWS / "branch-intake.yml", GhConfig(root=Path("."))
    )
    steps = yaml.safe_load(rendered)["jobs"]["draft"]["steps"]
    (script,) = [s["run"] for s in steps if s.get("name") == "Create exactly one draft PR"]
    for name, text in (("vibey-gh", VIBEY_GH), ("gh", GH)):
        stub = tmp_path / name
        stub.write_text(text, encoding="utf-8")
        stub.chmod(0o755)
    calls = tmp_path / "calls"
    arguments = tmp_path / "arguments"
    calls.write_text("")
    arguments.write_text("")
    subprocess.run(
        ["bash", "-c", script],
        check=True,
        env={
            "PATH": f"{tmp_path}:/usr/bin:/bin",
            "CALLS": str(calls),
            "ARGUMENTS": str(arguments),
            "HAS_FORGE": has_forge,
            "EXISTING": existing,
            "REPO": "owner/name",
            "HEAD_REF": "feat/x",
            "BASE_REF": "develop",
            "HEAD_MESSAGE": "feat: a title\n\nand a body",
        },
    )
    return calls.read_text().splitlines(), arguments.read_text().splitlines()


@pytest.mark.parametrize(
    ("has_forge", "expected"),
    [
        ("yes", ["vibey-gh forge change-request find", "vibey-gh forge change-request create"]),
        ("no", ["gh pr list", "gh pr create"]),
    ],
)
def test_a_new_branch_gets_one_draft(tmp_path: Path, has_forge: str, expected: list[str]) -> None:
    calls, arguments = _run(tmp_path, has_forge=has_forge, existing="")
    assert calls == expected
    assert "--draft" in arguments
    assert arguments[arguments.index("--title") + 1] == "feat: a title"
    assert arguments[arguments.index("--base") + 1] == "develop"
    assert arguments[arguments.index("--head") + 1] == "feat/x"


@pytest.mark.parametrize("has_forge", ["yes", "no"])
def test_a_tracked_branch_gets_no_second_draft(tmp_path: Path, has_forge: str) -> None:
    calls, arguments = _run(tmp_path, has_forge=has_forge, existing="7")
    assert len(calls) == 1
    assert arguments == []


def test_the_tooling_never_comes_from_the_pushed_branch() -> None:
    rendered = Action.render_workflow(
        Action.WORKFLOWS / "branch-intake.yml", GhConfig(root=Path("."))
    )
    checkout = yaml.safe_load(rendered)["jobs"]["draft"]["steps"][0]["with"]
    assert checkout["ref"] == "${{ github.event.repository.default_branch }}"
    assert checkout["persist-credentials"] is False
