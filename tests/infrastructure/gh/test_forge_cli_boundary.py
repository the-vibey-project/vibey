# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Only the GitHub adapter and its transport run `gh` (#1577, ADR-0017).

The rule is not yet whole, so the modules and templates that still break it are named below.
Both lists are exact: a new offender fails, and so does an entry that no longer offends, so
they only shrink.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PACKAGE = REPO / "src" / "vibey"
SERVICES = "infrastructure/gh/services/"

# The GitHub adapter, its transport, its snapshot reader, and the one composition point.
ADAPTER = frozenset(
    SERVICES + name
    for name in (
        "gh_transport.py",
        "git_hub_forge.py",
        "github_forge_reader.py",
        "forge_selector.py",
    )
)

# Still to move onto the adapter (#1577). Remove a line with the move that frees it.
STILL_DIRECT = frozenset(
    (
        "cli/gh/services/cli.py",
        SERVICES + "advisory_gate.py",
        SERVICES + "approval_check.py",
        SERVICES + "approver_run.py",
        SERVICES + "branch_health.py",
        SERVICES + "changelog.py",
        SERVICES + "ci_nightly.py",
        SERVICES + "github_state.py",
        SERVICES + "issue_triage.py",
        SERVICES + "pin_actions.py",
        SERVICES + "profile_drift.py",
        SERVICES + "release_history.py",
        SERVICES + "review_outcome_reader.py",
        SERVICES + "ruleset_drift.py",
        SERVICES + "sabbath_guard.py",
        SERVICES + "sovereign_runner.py",
        SERVICES + "tracking_issue.py",
    )
)

TEMPLATES_STILL_DIRECT = frozenset(
    (
        "automation-bootstrap.yml",
        "branch-intake.yml",
        "branch-sync.yml",
        "conventional-commits.yml",
        "conversation.yml",
        "documentation.yml",
        "github-release.yml",
        "issue-automation.yml",
        "merge-train.yml",
        "pr-evaluate.yml",
        "pr-review.yml",
        "release-repair.yml",
        "release-surfaces.yml",
        "repository-profile.yml",
    )
)


class Boundary:
    """Finds the places in a module or a workflow template that run `gh`."""

    @staticmethod
    def offends(source: str) -> bool:
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ImportFrom) and (node.module or "").endswith(".gh_transport"):
                return True
            if isinstance(node, (ast.List, ast.Tuple)) and node.elts:
                first = node.elts[0]
                if isinstance(first, ast.Constant) and first.value == "gh":
                    return True
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "GithubState"
                and node.attr in {"gh_json", "repository"}
            ):
                return True
            if (
                isinstance(node, ast.Call)
                and getattr(node.func, "attr", "") == "which"
                and any(isinstance(a, ast.Constant) and a.value == "gh" for a in node.args)
            ):
                return True
        return False

    @staticmethod
    def template_offends(text: str) -> bool:
        code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
        command = r"(?<![\w./-])gh (api|auth|issue|label|pr|release|repo|run|secret|workflow)\b"
        return re.search(command, code) is not None


def test_the_checker_finds_each_way_of_running_gh() -> None:
    assert Boundary.offends('subprocess.run(["gh", "pr", "list"])')
    assert Boundary.offends('run(("gh", "auth", "status"))')
    assert Boundary.offends("from a.services.gh_transport import GhTransport")
    assert Boundary.offends("GithubState.repository()")
    assert Boundary.offends('shutil.which("gh")')
    assert not Boundary.offends('x = ["git", "gh"]\nGithubState.render_body()')
    assert Boundary.template_offends("run: gh pr list")
    assert not Boundary.template_offends("# gh pr list\nrun: vibey-gh pr-automation")


def test_no_module_outside_the_adapter_runs_gh() -> None:
    found = {
        path.relative_to(PACKAGE).as_posix()
        for context in ("infrastructure/gh", "cli/gh", "domain/gh")
        for path in (PACKAGE / context).rglob("*.py")
        if Boundary.offends(path.read_text(encoding="utf-8"))
    }
    assert found - ADAPTER == STILL_DIRECT


def test_no_new_workflow_template_runs_gh() -> None:
    templates = PACKAGE / "infrastructure" / "gh"
    found = {
        path.name
        for path in templates.rglob("*.yml")
        if Boundary.template_offends(path.read_text(encoding="utf-8"))
    }
    assert found == TEMPLATES_STILL_DIRECT
