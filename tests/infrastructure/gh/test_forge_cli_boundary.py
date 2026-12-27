# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Only the GitHub adapter and its transport run `gh` (#1577, ADR-0017).

The modules keep the rule. The workflow templates do not yet, so each one's calls are counted
below. The counts are exact: a new call fails, and so does a count that is now too high, so they
only shrink.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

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

# How many times each template still runs `gh`: (outside, inside) a marked bootstrap
# fallback, the branch a step takes when the installed vibey-gh lacks the forge verbs (#2710).
TEMPLATE_GH_CALLS: dict[str, tuple[int, int]] = {
    "automation-bootstrap.yml": (6, 0),
    "branch-intake.yml": (0, 2),
    "branch-sync.yml": (0, 2),
    "conventional-commits.yml": (0, 1),
    "conversation.yml": (4, 0),
    "documentation.yml": (1, 0),
    "github-release.yml": (2, 0),
    "issue-automation.yml": (5, 10),
    "merge-train.yml": (0, 2),
    "pr-evaluate.yml": (6, 3),
    "pr-review.yml": (23, 17),
    "release-repair.yml": (5, 0),
    "release-surfaces.yml": (6, 1),
    "repository-profile.yml": (0, 9),
}

FALLBACK_BEGIN = "# bootstrap-fallback: begin"
FALLBACK_END = "# bootstrap-fallback: end"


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
    def template_calls(text: str) -> tuple[int, int]:
        """`gh` commands on non-comment lines: (outside, inside) the fallback markers."""
        command = r"(?<![\w./-])gh (api|auth|issue|label|pr|release|repo|run|secret|workflow)\b"
        counts = [0, 0]
        inside = 0
        for line in text.splitlines():
            stripped = line.strip()
            if stripped == FALLBACK_BEGIN:
                assert not inside, "nested bootstrap fallback"
                inside = 1
            elif stripped == FALLBACK_END:
                assert inside, "bootstrap fallback ended without a beginning"
                inside = 0
            elif not stripped.startswith("#"):
                counts[inside] += len(re.findall(command, line))
        assert not inside, "bootstrap fallback never ends"
        return counts[0], counts[1]


def test_the_checker_finds_each_way_of_running_gh() -> None:
    assert Boundary.offends('subprocess.run(["gh", "pr", "list"])')
    assert Boundary.offends('run(("gh", "auth", "status"))')
    assert Boundary.offends("from a.services.gh_transport import GhTransport")
    assert Boundary.offends("GithubState.repository()")
    assert Boundary.offends('shutil.which("gh")')
    assert not Boundary.offends('x = ["git", "gh"]\nGithubState.render_body()')
    assert Boundary.template_calls("run: gh pr list; gh api x") == (2, 0)
    assert Boundary.template_calls("# gh pr list\nrun: vibey-gh pr-automation") == (0, 0)
    fallback = f"gh pr view\n  {FALLBACK_BEGIN}\n  gh pr list\n  {FALLBACK_END}\ngh api x"
    assert Boundary.template_calls(fallback) == (2, 1)


@pytest.mark.parametrize("text", [FALLBACK_BEGIN, FALLBACK_END, f"{FALLBACK_BEGIN}\n" * 2])
def test_unbalanced_fallback_markers_are_refused(text: str) -> None:
    with pytest.raises(AssertionError):
        Boundary.template_calls(text)


def test_no_module_outside_the_adapter_runs_gh() -> None:
    found = {
        path.relative_to(PACKAGE).as_posix()
        for context in ("infrastructure/gh", "cli/gh", "domain/gh")
        for path in (PACKAGE / context).rglob("*.py")
        if Boundary.offends(path.read_text(encoding="utf-8"))
    }
    assert found - ADAPTER == set()


def test_no_workflow_template_gains_a_gh_call() -> None:
    """Exact in both directions: a new call fails, and so does a count left too high."""
    templates = PACKAGE / "infrastructure" / "gh"
    found = {
        path.name: counts
        for path in templates.rglob("*.yml")
        if (counts := Boundary.template_calls(path.read_text(encoding="utf-8"))) != (0, 0)
    }
    assert found == TEMPLATE_GH_CALLS


def test_every_fallback_sits_beside_the_forge_verb_it_replaces() -> None:
    for name, (_, fallback) in TEMPLATE_GH_CALLS.items():
        text = (PACKAGE / "infrastructure/gh/templates/workflows" / name).read_text("utf-8")
        assert not fallback or "vibey-gh forge " in text, name
