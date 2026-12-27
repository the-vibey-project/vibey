# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Only the GitHub adapter and its transport run `gh` (#1577, ADR-0017).

The modules keep the rule. The workflow templates do not yet, so the ones that still break it
are named below. The list is exact: a new offender fails, and so does an entry that no longer
offends, so it only shrinks.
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
        "git_hub_reads.py",
        "github_forge_reader.py",
        "forge_selector.py",
        "git_hub_approvals.py",
        "git_hub_runner_access.py",
        "git_hub_workflow_dispatch.py",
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
    assert found - ADAPTER == set()


def test_no_new_workflow_template_runs_gh() -> None:
    templates = PACKAGE / "infrastructure" / "gh"
    found = {
        path.name
        for path in templates.rglob("*.yml")
        if Boundary.template_offends(path.read_text(encoding="utf-8"))
    }
    assert found == TEMPLATES_STILL_DIRECT
