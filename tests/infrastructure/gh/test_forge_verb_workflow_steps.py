# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Branch sync's and issue automation's forge steps, run against stand-ins (#138).

Each step asks the forge through `vibey-gh forge` and falls back to `gh` only when the
installed tooling is too old to have those verbs. Every `forge` call a stand-in records is
also parsed by the real command line, so a misspelled verb or flag fails here.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.action import Action
from vibey.infrastructure.gh.services.forge_command import ForgeCommand

FORGE = [True, False]

# A stand-in for `vibey-gh` or `gh`. It records its arguments and answers from the
# environment. A release without the `forge` verbs exits 2 on them, as argparse does.
STAND_IN = """#!{python}
import json, os, pathlib, sys

name, args = pathlib.Path(sys.argv[0]).name, sys.argv[1:]
if name == "vibey-gh" and args[0] == "forge":
    if os.environ["HAS_FORGE"] != "yes":
        sys.exit(2)
    if "--help" in args:
        sys.exit(0)
with open(os.environ["CALLS"], "a") as calls:
    calls.write(json.dumps([name, *args]) + "\\n")
words = " ".join(args[:4])
if words.startswith("pr-automation self-heal"):
    print(json.dumps([{{"pr": 7, "head_sha": "abc", "healed": True}}]))
elif words.startswith("issue-automation list-eligible"):
    print(json.dumps([{{"issue": 5}}]))
elif "find" in args or args[:2] == ["pr", "list"]:
    print(os.environ.get("EXISTING", ""))
elif "issue view" in words and "title,body" in args or words.startswith("forge issue view"):
    print(json.dumps({{"title": "A title", "body": "A body"}}))
elif words.startswith("issue view"):
    print(os.environ.get("COMMENTS", ""))
elif "comment" in args:
    sys.exit(int(os.environ.get("COMMENT_STATUS", "0")))
"""


def _script(workflow: str, job: str, step: str) -> str:
    rendered = Action.render_workflow(Action.WORKFLOWS / workflow, GhConfig(root=Path(".")))
    steps = yaml.safe_load(rendered)["jobs"][job]["steps"]
    (script,) = [s["run"] for s in steps if s.get("name") == step]
    return script.replace("${{ github.event.repository.default_branch }}", "develop")


def _run(
    tmp_path: Path, script: str, *, forge: bool, status: int = 0, **env: str
) -> list[list[str]]:
    for name in ("vibey-gh", "gh"):
        stand_in = tmp_path / name
        stand_in.write_text(STAND_IN.format(python=sys.executable), encoding="utf-8")
        stand_in.chmod(0o755)
    calls = tmp_path / "calls"
    calls.write_text("")
    jq = shutil.which("jq")
    assert jq is not None
    done = subprocess.run(
        ["bash", "-c", script],
        check=False,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env={
            "PATH": f"{tmp_path}:{Path(jq).parent}:/usr/bin:/bin",
            "CALLS": str(calls),
            "HAS_FORGE": "yes" if forge else "no",
            "REPO": "owner/name",
            "ISSUE": "5",
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_OUTPUT": str(tmp_path / "output"),
            "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_RUN_ID": "1",
            **env,
        },
    )
    assert done.returncode == status, done.stderr
    made: list[list[str]] = [json.loads(line) for line in calls.read_text().splitlines()]
    parser = ForgeCommand.declare(argparse.ArgumentParser())
    for call in made:
        if call[:2] == ["vibey-gh", "forge"]:
            parser.parse_args(call[2:])
    return made


def _forge_calls(calls: list[list[str]]) -> list[str]:
    """The forge calls as `tool word word`, without the tooling's own subcommands."""
    own = ("pr-automation", "issue-automation")
    return [" ".join(c[: 4 if c[1] == "forge" else 3]) for c in calls if c[1] not in own]


@pytest.mark.parametrize("forge", FORGE)
def test_a_healed_pull_request_is_dispatched_again(tmp_path: Path, forge: bool) -> None:
    script = _script("branch-sync.yml", "heal", "Refill and re-dispatch")
    calls = _run(tmp_path, script, forge=forge)
    (dispatch,) = [c for c in calls if c[1] != "pr-automation"]
    assert dispatch[0] == ("vibey-gh" if forge else "gh")
    assert {"pr-evaluate.yml", "owner/name", "develop", "pr=7", "head_sha=abc"} <= set(dispatch)


@pytest.mark.parametrize("forge", FORGE)
def test_an_eligible_issue_is_dispatched(tmp_path: Path, forge: bool) -> None:
    script = _script("issue-automation.yml", "recovery", "Dispatch every eligible open issue once")
    calls = _run(tmp_path, script, forge=forge)
    (dispatch,) = [c for c in calls if c[1] != "issue-automation"]
    assert dispatch[0] == ("vibey-gh" if forge else "gh")
    assert {"issue-automation.yml", "owner/name", "develop", "issue=5"} <= set(dispatch)


@pytest.mark.parametrize(
    ("forge", "expected"),
    [(True, ["vibey-gh forge issue label"]), (False, ["gh issue edit"])],
)
def test_the_attempt_is_marked_in_progress(
    tmp_path: Path, forge: bool, expected: list[str]
) -> None:
    script = _script("issue-automation.yml", "solve", "Mark the solution attempt in progress")
    calls = _run(tmp_path, script, forge=forge)
    assert _forge_calls(calls) == expected
    assert "vibey-gh:solving" in calls[-1]


def _publish_tail() -> str:
    """The part of the publish step after the push: the only part that asks the forge."""
    rendered = Action.render_workflow(
        Action.WORKFLOWS / "issue-automation.yml", GhConfig(root=Path("."))
    )
    steps = yaml.safe_load(rendered)["jobs"]["solve"]["steps"]
    (script,) = [s["run"] for s in steps if s.get("id") == "publish"]
    return "set -euo pipefail\n" + script[script.index("# A released") :]


PUBLISH = {
    "BRANCH": "vibey/issue-5",
    "BASE_REF": "develop",
    "PR_TITLE": "fix: a title",
    "DRAFT_PR": "true",
    "STRUCTURED": json.dumps({"summary": "s", "root_cause": "r", "approach": "a"}),
}


@pytest.mark.parametrize(
    ("forge", "expected"),
    [
        (
            True,
            [
                "vibey-gh forge change-request find",
                "vibey-gh forge change-request create",
                "vibey-gh forge change-request find",
            ],
        ),
        (False, ["gh pr list", "gh pr create", "gh pr list"]),
    ],
)
def test_a_solution_gets_a_draft_pull_request(
    tmp_path: Path, forge: bool, expected: list[str]
) -> None:
    calls = _run(tmp_path, _publish_tail(), forge=forge, **PUBLISH)
    assert _forge_calls(calls) == expected
    created = calls[1]
    assert "--draft" in created
    assert created[created.index("--base") + 1] == "develop"
    assert created[created.index("--head") + 1] == "vibey/issue-5"


@pytest.mark.parametrize("forge", FORGE)
def test_an_already_proposed_branch_gets_no_second_one(tmp_path: Path, forge: bool) -> None:
    calls = _run(tmp_path, _publish_tail(), forge=forge, EXISTING="9", **PUBLISH)
    assert len(calls) == 1
    assert (tmp_path / "output").read_text() == "pull_request=9\n"


def _persist(tmp_path: Path, *, forge: bool, status: int = 0, **env: str) -> list[list[str]]:
    script = _script(
        "issue-automation.yml", "solve", "Persist the solution attempt and report back on the issue"
    )
    values = {"BRANCH": "b", "ATTEMPT": "1", "PUBLISHED": "true", "AGENT_RESULT": "failure"}
    return _run(tmp_path, script, forge=forge, status=status, **{**values, **env})


@pytest.mark.parametrize(
    ("forge", "expected"),
    [
        (True, ["vibey-gh forge issue comment"] + ["vibey-gh forge issue label"] * 2),
        (False, ["gh issue view", "gh issue comment", "gh issue edit", "gh issue edit"]),
    ],
)
def test_an_attempt_with_no_result_says_so(
    tmp_path: Path, forge: bool, expected: list[str]
) -> None:
    calls = _persist(tmp_path, forge=forge)
    assert _forge_calls(calls) == expected
    assert "vibey-gh:solving" in calls[-1]


@pytest.mark.parametrize("forge", FORGE)
def test_a_refused_comment_still_clears_the_label_and_fails(tmp_path: Path, forge: bool) -> None:
    calls = _persist(tmp_path, forge=forge, status=1, COMMENT_STATUS="1")
    assert "vibey-gh:solving" in calls[-1]


@pytest.mark.parametrize("forge", FORGE)
@pytest.mark.parametrize(
    ("answer", "label"),
    [
        ({"needs_human": True}, "vibey-gh:solve-blocked"),
        ({"needs_human": False}, "vibey-gh:solution-proposed"),
    ],
)
def test_a_result_is_labelled(
    tmp_path: Path, forge: bool, answer: dict[str, Any], label: str
) -> None:
    calls = _persist(tmp_path, forge=forge, STRUCTURED=json.dumps(answer), PULL_REQUEST="9")
    assert label in calls[-2]
    assert "vibey-gh:solving" in calls[-1]


@pytest.mark.parametrize("forge", FORGE)
def test_the_issue_text_is_fetched_for_triage(tmp_path: Path, forge: bool) -> None:
    script = _script("issue-automation.yml", "solve-fallback", "Fetch the issue text")
    _run(tmp_path, script, forge=forge)
    assert (tmp_path / "issue.md").read_text() == "# A title\n\nA body\n"


def _triage(tmp_path: Path, *, forge: bool, **env: str) -> list[list[str]]:
    verdict = {
        "root_cause": "r",
        "approach": "a",
        "files_likely_involved": [],
        "risks": [],
        "summary": "s",
    }
    (tmp_path / "triage.json").write_text(json.dumps(verdict))
    script = _script(
        "issue-automation.yml", "solve-fallback", "Post one deduplicated triage comment"
    )
    return _run(tmp_path, script, forge=forge, **env)


def test_the_triage_comment_is_posted_once_through_the_verb(tmp_path: Path) -> None:
    (call,) = _triage(tmp_path, forge=True)
    assert call[call.index("--once") + 1] == "<!-- vibey-gh:local-triage -->"
    assert (
        Path(call[call.index("--body-file") + 1])
        .read_text()
        .startswith(call[call.index("--once") + 1])
    )


@pytest.mark.parametrize(
    ("comments", "expected"),
    [
        ("", ["gh issue view", "gh issue comment"]),
        ("<!-- vibey-gh:local-triage -->", ["gh issue view"]),
    ],
)
def test_the_old_tooling_still_deduplicates_the_triage_comment(
    tmp_path: Path, comments: str, expected: list[str]
) -> None:
    assert _forge_calls(_triage(tmp_path, forge=False, COMMENTS=comments)) == expected
