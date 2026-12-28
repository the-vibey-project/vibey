# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The review chain's and its neighbours' forge steps, run against stand-ins (#138).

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

import pytest
import yaml

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.action import Action
from vibey.infrastructure.gh.services.forge_command import ForgeCommand

FORGE = [True, False]

# A stand-in for `vibey-gh`, `gh`, `git` and `curl`. It records its arguments and answers
# from `ANSWERS`, a list of `[words, exit, stdout]`: the first whose words are all in the
# call. A release without the `forge` verbs exits 2 on them, as argparse does.
STAND_IN = """#!{python}
import json, os, pathlib, sys

name, args = pathlib.Path(sys.argv[0]).name, sys.argv[1:]
if name == "git":
    sys.exit(0)
if name == "curl":
    print("404", end="")
    sys.exit(0)
if name == "vibey-gh" and args[0] == "forge":
    if os.environ["HAS_FORGE"] != "yes":
        sys.exit(2)
    if "--help" in args:
        sys.exit(0)
with open(os.environ["CALLS"], "a") as calls:
    calls.write(json.dumps([name, *args]) + "\\n")
words = " ".join(args)
for wanted, status, out in json.loads(os.environ["ANSWERS"]):
    if all(part in words for part in wanted.split()):
        if status:
            print("gh: Not Found (HTTP 404)" if status == 3 else "boom", file=sys.stderr)
            sys.exit(3 if status == 3 and name == "vibey-gh" else 1)
        if "--output" in args:
            pathlib.Path(args[args.index("--output") + 1]).write_text(out)
        elif out:
            print(out)
        break
"""

Calls = list[list[str]]


def _script(workflow: str, job: str, step: str) -> str:
    rendered = Action.render_workflow(Action.WORKFLOWS / workflow, GhConfig(root=Path(".")))
    steps = yaml.safe_load(rendered)["jobs"][job]["steps"]
    (found,) = [s for s in steps if s.get("name") == step]
    return str(found["run"]).replace("${{ inputs.dry_run }}", "false")


def _run(
    tmp_path: Path,
    script: str,
    answers: list[tuple[str, int, str]],
    *,
    forge: bool,
    status: int = 0,
    **env: str,
) -> Calls:
    for name in ("vibey-gh", "gh", "git", "curl"):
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
            "ANSWERS": json.dumps(answers),
            "HAS_FORGE": "yes" if forge else "no",
            "REPO": "owner/name",
            "GH_REPO": "owner/name",
            "GITHUB_REPOSITORY": "owner/name",
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_RUN_ID": "1",
            "GH_TOKEN": "t",
            "PR": "7",
            "HEAD_SHA": "abc",
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_OUTPUT": str(tmp_path / "output"),
            "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
            **env,
        },
    )
    assert done.returncode == status, done.stderr
    made: Calls = [json.loads(line) for line in calls.read_text().splitlines()]
    parser = ForgeCommand.declare(argparse.ArgumentParser())
    for call in made:
        if call[:2] == ["vibey-gh", "forge"]:
            parser.parse_args(call[2:])
    return made


def _asked(calls: Calls, *, forge: bool) -> None:
    """Every forge question went to one side: the verbs, or `gh` under an old release."""
    sides = {
        "vibey-gh" if c[:2] == ["vibey-gh", "forge"] else c[0]
        for c in calls
        if c[0] == "gh" or c[:2] == ["vibey-gh", "forge"]
    }
    assert sides == {"vibey-gh" if forge else "gh"}


def _output(tmp_path: Path) -> list[str]:
    return (tmp_path / "output").read_text().splitlines()


@pytest.mark.parametrize("forge", FORGE)
@pytest.mark.parametrize("workflow", ["pr-review.yml", "pr-evaluate.yml"])
def test_a_completed_run_is_resolved_to_its_pull_request(
    tmp_path: Path, forge: bool, workflow: str
) -> None:
    script = _script(workflow, "evaluate", "Resolve the PR and exact head")
    answers = [("commit change-request", 0, "7"), ("/pulls", 0, "7")]
    calls = _run(tmp_path, script, answers, forge=forge, EVENT_SHA="abc")
    _asked(calls, forge=forge)
    assert _output(tmp_path) == ["pr=7", "head_sha=abc"]


@pytest.mark.parametrize("forge", FORGE)
def test_a_named_pull_request_is_resolved_to_its_head(tmp_path: Path, forge: bool) -> None:
    script = _script("pr-review.yml", "evaluate", "Resolve the PR and exact head")
    calls = _run(tmp_path, script, [("headRefOid", 0, "abc")], forge=forge, INPUT_PR="7")
    _asked(calls, forge=forge)
    assert _output(tmp_path) == ["pr=7", "head_sha=abc"]


def test_neither_a_pull_request_nor_a_head_is_refused(tmp_path: Path) -> None:
    script = _script("pr-review.yml", "evaluate", "Resolve the PR and exact head")
    assert _run(tmp_path, script, [], forge=True, status=1) == []


@pytest.mark.parametrize("forge", FORGE)
@pytest.mark.parametrize("workflow", ["pr-review.yml", "pr-evaluate.yml"])
def test_branch_ownership_is_read(tmp_path: Path, forge: bool, workflow: str) -> None:
    script = _script(workflow, "evaluate", "Read branch ownership")
    view = json.dumps(
        {
            "headRefName": "feat/x",
            "baseRefName": "develop",
            "headRepository": {"nameWithOwner": "fork/name"},
            "isCrossRepository": True,
        }
    )
    answers = [
        ("--field headRefName", 0, "feat/x"),
        ("--field baseRefName", 0, "develop"),
        ("--field headRepository", 0, "fork/name"),
        ("--field isCrossRepository", 0, "true"),
        ("pr view", 0, view),
    ]
    _asked(_run(tmp_path, script, answers, forge=forge), forge=forge)
    assert _output(tmp_path) == [
        "head_ref=feat/x",
        "base_ref=develop",
        "head_repo=fork/name",
        "fork=true",
    ]


@pytest.mark.parametrize("forge", FORGE)
def test_the_exact_head_diff_is_fetched(tmp_path: Path, forge: bool) -> None:
    script = _script("pr-review.yml", "review-sovereign", "Fetch the exact-head diff")
    answers = [("diff", 0, "+x"), ("headRefOid", 0, "abc")]
    _asked(_run(tmp_path, script, answers, forge=forge), forge=forge)
    assert (tmp_path / "pr.diff").read_text() == "+x\n"


@pytest.mark.parametrize("forge", FORGE)
def test_a_head_that_moved_gives_no_diff(tmp_path: Path, forge: bool) -> None:
    script = _script("pr-review.yml", "review-sovereign", "Fetch the exact-head diff")
    answers = [("diff", 0, "+x"), ("headRefOid", 0, "def")]
    _run(tmp_path, script, answers, forge=forge, status=1)
    assert _output(tmp_path) == ["code=head_moved"]


@pytest.mark.parametrize("forge", FORGE)
def test_a_refused_diff_is_rebuilt_from_the_base(tmp_path: Path, forge: bool) -> None:
    script = _script("pr-review.yml", "review-sovereign", "Fetch the exact-head diff")
    answers = [("diff", 1, ""), ("baseRefOid", 0, "base")]
    calls = _run(tmp_path, script, answers, forge=forge)
    assert any("baseRefOid" in " ".join(c) for c in calls)


DOCUMENTS = "Fetch the documents the whole review judges"
SOURCES = "Fetch the changed files the review reads as reference"


@pytest.mark.parametrize("forge", FORGE)
@pytest.mark.parametrize(("answer", "status"), [(0, 0), (3, 0), (1, 1)])
def test_a_document_is_fetched_absent_or_refused(
    tmp_path: Path, forge: bool, answer: int, status: int
) -> None:
    script = _script("pr-review.yml", "review-sovereign", DOCUMENTS)
    answers = [("README.md", answer, "text")]
    calls = _run(tmp_path, script, answers, forge=forge, status=status, PATHS="README.md")
    _asked(calls, forge=forge)
    if status == 0:
        assert (tmp_path / "context" / "README.md").exists() == (answer == 0)


@pytest.mark.parametrize("forge", FORGE)
def test_only_readable_changed_files_are_fetched(tmp_path: Path, forge: bool) -> None:
    script = _script("pr-review.yml", "review-sovereign", SOURCES)
    listed = "src/a.py\n../escape\nsrc/../b\nhas space\n$(x)\nsrc/gone.py\nsrc/logo.png"
    answers = [
        ("present-paths", 0, listed),
        ("/files", 0, listed),
        ("src/gone.py", 1, ""),
        ("src/logo.png", 0, "a\0b"),
        ("src/a.py", 0, "a = 1"),
    ]
    calls = _run(tmp_path, script, answers, forge=forge, MAX_FILES="9", MAX_BYTES="99", EXCLUDE="")
    _asked(calls, forge=forge)
    assert (tmp_path / "changed-files").read_text() == "src/a.py\nsrc/gone.py\nsrc/logo.png\n"
    assert (tmp_path / "sources" / "src" / "a.py").is_file()
    assert not (tmp_path / "sources" / "src" / "gone.py").exists()
    assert not (tmp_path / "sources" / "src" / "logo.png").exists()


@pytest.mark.parametrize("forge", FORGE)
def test_an_unlisted_change_is_read_without_sources(tmp_path: Path, forge: bool) -> None:
    script = _script("pr-review.yml", "review-sovereign", SOURCES)
    answers = [("present-paths", 1, ""), ("/files", 1, "")]
    calls = _run(tmp_path, script, answers, forge=forge, MAX_FILES="9", MAX_BYTES="9", EXCLUDE="")
    assert len(calls) == 1


@pytest.mark.parametrize("forge", FORGE)
def test_the_repair_is_marked(tmp_path: Path, forge: bool) -> None:
    script = _script("pr-review.yml", "repair", "Mark repair in progress")
    # The step also installs the tooling; only what follows the install is run here.
    script = script[script.index("(cd ") :].replace("(cd automation", "(cd .")
    calls = _run(tmp_path, script, [], forge=forge)
    assert "vibey-gh:repairing" in calls[-1]
    assert (calls[-1][0] == "vibey-gh") == forge


@pytest.mark.parametrize("forge", FORGE)
def test_failed_check_evidence_is_collected(tmp_path: Path, forge: bool) -> None:
    script = _script("pr-review.yml", "repair", "Collect exact-head failed-check evidence")
    url = "https://github.com/owner/name/actions/runs/42/job/1"
    checks = json.dumps(
        [
            {"name": "gates", "conclusion": "failure", "details_url": url},
            {"name": "docs", "conclusion": "success", "details_url": url},
        ]
    )
    answers = [
        ("check-run list", 0, checks),
        ("check-runs", 0, f"gates\tfailure\t{url}"),
        ("42", 0, "the log"),
    ]
    _asked(_run(tmp_path, script, answers, forge=forge), forge=forge)
    evidence = (tmp_path / "diagnostics" / "failed-checks.txt").read_text()
    assert "===== gates (failure) =====" in evidence and "the log" in evidence
    assert "docs" not in evidence


@pytest.mark.parametrize("forge", FORGE)
@pytest.mark.parametrize(
    ("step", "label"),
    [
        ("A spent budget goes to a person", "vibey-gh:repair-exhausted"),
        ("Record the attempt, or hand the branch to a person", "vibey-gh:automation-blocked"),
    ],
)
def test_an_unrepaired_branch_goes_to_a_person(
    tmp_path: Path, forge: bool, step: str, label: str
) -> None:
    script = _script("pr-review.yml", "publish-sovereign-repair", step)
    calls = _run(tmp_path, script, [], forge=forge, PUSHED="false", OUTCOME="no-patch")
    _asked(calls, forge=forge)
    assert len(calls) == 2 and label in calls[0] and "comment" in calls[1]


@pytest.mark.parametrize("forge", FORGE)
def test_branch_sync_hands_git_the_forge_credential(tmp_path: Path, forge: bool) -> None:
    script = _script("branch-sync.yml", "sync", "Reconcile every open branch")
    calls = _run(tmp_path, script, [], forge=forge)
    assert ("setup-git" in calls[0]) and (calls[0][0] == "vibey-gh") == forge
    assert calls[-1] == ["vibey-gh", "reconcile-branches"]


@pytest.mark.parametrize("forge", FORGE)
def test_the_other_release_channel_is_restored(tmp_path: Path, forge: bool) -> None:
    script = _script("release-surfaces.yml", "docs", "Restore the other release channel")
    (tmp_path / "channel-site").mkdir()
    answers = [("actions/artifacts", 0, "42")]
    calls = _run(tmp_path, script, answers, forge=forge, CHANNEL="dev", OTHER_CHANNEL="main")
    assert calls[-1][0] == ("vibey-gh" if forge else "gh")
    assert {"download", "42", "docs-main", "pages/main"} <= set(calls[-1])


@pytest.mark.parametrize("forge", FORGE)
@pytest.mark.parametrize(("head", "status"), [("abc", 0), ("def", 1)])
def test_a_stale_head_is_rejected(tmp_path: Path, forge: bool, head: str, status: int) -> None:
    script = _script("conventional-commits.yml", "enforce", "Reject a stale head")
    answers = [("headRefOid", 0, head)]
    calls = _run(tmp_path, script, answers, forge=forge, status=status)
    _asked(calls, forge=forge)
    assert len(calls) == 1 and "headRefOid" in " ".join(calls[0])
