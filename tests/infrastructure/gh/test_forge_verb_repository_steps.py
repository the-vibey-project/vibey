# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The merge train's and the repository profile's forge steps, run against stand-ins (#138).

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

# A stand-in for `vibey-gh`, `gh` and `curl`. It records its arguments and answers from
# the environment. A release without the `forge` verbs exits 2 on them, as argparse does.
STAND_IN = """#!{python}
import json, os, pathlib, sys

name, args = pathlib.Path(sys.argv[0]).name, sys.argv[1:]
if name == "curl":
    print(json.dumps({{"token": "t"}}))
    sys.exit(0)
if name == "vibey-gh" and args[0] == "forge":
    if os.environ["HAS_FORGE"] != "yes":
        sys.exit(2)
    if "--help" in args:
        sys.exit(0)
with open(os.environ["CALLS"], "a") as calls:
    calls.write(json.dumps([name, *args]) + "\\n")
words = " ".join(args)
refused = os.environ.get("REFUSE", "")
if refused and refused in words:
    print("gh: " + os.environ.get("REFUSAL", "boom (HTTP 500)"), file=sys.stderr)
    sys.exit(1)
topics = sorted(json.loads(os.environ.get("CONFIG_TOPICS") or '{{"names": []}}')["names"])
settings = json.loads(os.environ.get("CONFIG_SETTINGS") or "{{}}")
endpoints = {{
    "vulnerability-alerts": "vulnerability_alerts",
    "automated-security-fixes": "automated_security_fixes",
}}
endpoint = next((e for e in endpoints if e in words), "")
writes = any(w in args for w in ("--method", "--enable", "--disable", "update", "--set"))
if "commit change-request" in words or "/pulls" in words:
    print("7")
elif "workflow" in words or writes or words.startswith("rulesets"):
    pass
elif endpoint:
    on = settings[endpoints[endpoint]]
    if name == "vibey-gh":
        print(json.dumps(on))
    elif not on:
        print("gh: Not Found (HTTP 404)", file=sys.stderr)
        sys.exit(1)
elif "has " in words or "per_page=1" in words:
    print("true" if name == "vibey-gh" else "1")
elif "topics" in words:
    print("\\n".join(topics) if name == "vibey-gh" else ",".join(topics))
elif "protected" in words or "branches/" in words:
    print(os.environ.get("PROTECTED", "true"))
elif "repository view" in words or args[:1] == ["api"]:
    print(os.environ["ACTUAL"])
"""


def _step(workflow: str, job: str, step: str) -> tuple[str, dict[str, str]]:
    rendered = Action.render_workflow(Action.WORKFLOWS / workflow, GhConfig(root=Path(".")))
    steps = yaml.safe_load(rendered)["jobs"][job]["steps"]
    (found,) = [s for s in steps if s.get("name") == step]
    # macOS ships a bash without `,,`, and the case of a stand-in's name does not matter.
    script = found["run"].replace(",,}", "}")
    declared = {
        key: str(value) for key, value in found.get("env", {}).items() if "${{" not in str(value)
    }
    return script, declared


def _run(
    tmp_path: Path, script: str, *, forge: bool, status: int = 0, **env: str
) -> list[list[str]]:
    for name in ("vibey-gh", "gh", "curl"):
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
            "OWNER": "owner",
            "REPO_NAME": "name",
            "GH_TOKEN": "t",
            "GHCR_TOKEN": "t",
            "GITHUB_ACTOR": "someone",
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_OUTPUT": str(tmp_path / "output"),
            "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
            **env,
        },
    )
    assert (done.returncode == 0) == (status == 0), done.stderr
    made: list[list[str]] = [json.loads(line) for line in calls.read_text().splitlines()]
    parser = ForgeCommand.declare(argparse.ArgumentParser())
    for call in made:
        if call[:2] == ["vibey-gh", "forge"]:
            parser.parse_args(call[2:])
    return made


def _tools(calls: list[list[str]]) -> set[str]:
    return {c[0] for c in calls if c[0] != "curl" and c[1] != "rulesets"}


@pytest.mark.parametrize("forge", FORGE)
def test_the_train_resolves_the_pull_request_of_a_commit(tmp_path: Path, forge: bool) -> None:
    script, _ = _step("merge-train.yml", "merge", "Resolve the gated PR")
    calls = _run(tmp_path, script, forge=forge, EVENT_SHA="abc", INPUT_PR="")
    assert _tools(calls) == {"vibey-gh" if forge else "gh"}
    assert (tmp_path / "output").read_text() == "pr=7\n"


@pytest.mark.parametrize("forge", FORGE)
def test_the_train_hands_merged_work_to_promotion(tmp_path: Path, forge: bool) -> None:
    script, _ = _step("merge-train.yml", "merge", "Hand merged work to promotion")
    assert "${{" not in script  # an expression pasted into a shell script can run as code
    (dispatch,) = _run(tmp_path, script, forge=forge, DEFAULT_BRANCH="develop")
    assert dispatch[0] == ("vibey-gh" if forge else "gh")
    assert {"promote-to-main.yml", "owner/name", "develop"} <= set(dispatch)


UPDATE = "Update identity, Pages homepage, and topics"


@pytest.mark.parametrize("forge", FORGE)
def test_the_profile_is_written(tmp_path: Path, forge: bool) -> None:
    script, env = _step("repository-profile.yml", "reconcile", UPDATE)
    calls = _run(tmp_path, script, forge=forge, **env)
    assert _tools(calls) == {"vibey-gh" if forge else "gh"}
    assert len(calls) == 4
    if forge:
        sent = json.loads((tmp_path / "repository.json").read_text())
        assert sent["homepage"] == "https://owner.github.io/name/"
        assert "vulnerability_alerts" not in sent
        assert [c[-3] for c in calls[2:]] == ["--enable", "--enable"]


@pytest.mark.parametrize("forge", FORGE)
def test_a_token_without_authority_skips_the_write_loudly(tmp_path: Path, forge: bool) -> None:
    script, env = _step("repository-profile.yml", "reconcile", UPDATE)
    calls = _run(
        tmp_path,
        script,
        forge=forge,
        REFUSE="owner/name",
        REFUSAL="Resource not accessible by integration (HTTP 403)",
        **env,
    )
    assert len(calls) == 4


@pytest.mark.parametrize("forge", FORGE)
def test_any_other_refusal_fails_the_write(tmp_path: Path, forge: bool) -> None:
    script, env = _step("repository-profile.yml", "reconcile", UPDATE)
    assert len(_run(tmp_path, script, forge=forge, status=1, REFUSE="owner/name", **env)) == 1


def _verify(tmp_path: Path, *, forge: bool, status: int = 0, **env: str) -> list[list[str]]:
    script, declared = _step(
        "repository-profile.yml", "reconcile", "Verify public release surfaces"
    )
    settings = json.loads(declared["CONFIG_SETTINGS"])
    actual = {
        **settings,
        "description": "name — automated delivery, release provenance, and living documentation.",
        "homepage": "https://owner.github.io/name/",
    }
    branches = {"INTEGRATION_BRANCH": "develop", "RELEASE_BRANCH": "main"}
    values = {**declared, **branches, "ACTUAL": json.dumps(actual), **env}
    return _run(tmp_path, script, forge=forge, status=status, **values)


@pytest.mark.parametrize("forge", FORGE)
def test_the_profile_is_verified(tmp_path: Path, forge: bool) -> None:
    calls = _verify(tmp_path, forge=forge)
    assert _tools(calls) == {"vibey-gh" if forge else "gh"}
    assert "Repository profile reconciled" in (tmp_path / "summary").read_text()


@pytest.mark.parametrize("forge", FORGE)
@pytest.mark.parametrize(
    "broken",
    [
        {"PROTECTED": "false"},
        {"REFUSE": "topics"},
        {"REFUSE": "vulnerability-alerts"},
        {"REFUSE": "releases"},
    ],
)
def test_a_surface_that_cannot_be_proven_fails(
    tmp_path: Path, forge: bool, broken: dict[str, str]
) -> None:
    _verify(tmp_path, forge=forge, status=1, **broken)
    assert not (tmp_path / "summary").exists()
