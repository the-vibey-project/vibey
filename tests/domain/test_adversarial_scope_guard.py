# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An adversarial corpus against the mutation scope.

States what `MutationScope` does today (sub-doctrine 10.f): the traversals and secret files it
refuses, the paths it allows, how a declared scope confines it, and how an absolute path is
contained by whole path segments, so a sibling sharing the root's name prefix is outside it.
"""

from __future__ import annotations

import pytest

from vibey.domain.engine.models.scope_violation import ScopeViolation
from vibey.domain.engine.services.mutation_scope import MutationScope

ROOT = "/work/proj"

REFUSED = [
    "../x",
    "a/../../x",
    "/etc/passwd",
    "/work/proj/../proj2/x",
    ".git/config",
    "a/.git/hooks/pre-commit",
    ".GIT/config",
    ".env",
    ".env.local",
    "config/.env",
    "secrets.json",
    "home/id_rsa",
    "id_ed25519.pub",
    "src\\..\\..\\x",
    "",
    # Siblings and ancestors that share the root's text, not its path segments.
    "/work/projX",
    "/work/projX/",
    "/work/proj-old/x",
    "/work/proj.bak/x",
    "/work/projX/../proj/x",
    "/work/pro",
    # `..` out of the root is refused even where the path would lead back into it.
    "/work/proj/..",
    "/work/proj/../projX/x",
    "/work/proj/../proj/x",
]

ALLOWED = [
    ("src/a.py", "src/a.py"),
    ("/work/proj/src/a.py", "src/a.py"),
    ("src/./a.py", "src/a.py"),
    ("/work/proj", "."),
    ("/work/proj/", "."),
    ("/work/proj/src/", "src"),
    ("/work/proj//src/a.py", "src/a.py"),
    ("/work/proj/src/../tests/a.py", "tests/a.py"),
]


@pytest.mark.parametrize("path", REFUSED)
def test_traversal_and_secret_paths_are_refused(path: str) -> None:
    scope = MutationScope(worktree_root=ROOT)

    assert not scope.is_path_allowed(path)
    with pytest.raises(ScopeViolation):
        scope.validate_path(path)


@pytest.mark.parametrize(("path", "relative"), ALLOWED)
def test_paths_inside_the_root_are_allowed(path: str, relative: str) -> None:
    scope = MutationScope(worktree_root=ROOT)

    assert scope.is_path_allowed(path)
    assert scope.validate_path(path) == relative


@pytest.mark.parametrize(
    ("path", "allowed"),
    [
        ("src/a.py", True),
        ("./src/b.py", True),
        ("src", True),
        ("srcx/a.py", False),
        ("src/../tests/a.py", False),
        ("tests/a.py", False),
    ],
)
def test_a_declared_scope_confines_mutation(path: str, allowed: bool) -> None:
    scope = MutationScope(worktree_root=ROOT, allowed_paths=["src/"])

    assert scope.is_path_allowed(path) is allowed
    if not allowed:
        with pytest.raises(ScopeViolation):
            scope.validate_path(path)


def test_a_sibling_prefix_directory_is_refused() -> None:
    assert not MutationScope(worktree_root=ROOT).is_path_allowed("/work/projX/evil.py")


@pytest.mark.parametrize("root", ["/work/proj/", "/work/proj//", "\\work\\proj\\"])
def test_trailing_separators_on_the_root_do_not_change_containment(root: str) -> None:
    scope = MutationScope(worktree_root=root)

    assert scope.validate_path("/work/proj/src/a.py") == "src/a.py"
    assert scope.validate_path("/work/proj") == "."
    assert not scope.is_path_allowed("/work/projX/evil.py")


def test_the_filesystem_root_as_worktree_contains_every_absolute_path() -> None:
    assert MutationScope(worktree_root="/").validate_path("/src/a.py") == "src/a.py"


def test_the_root_itself_is_outside_a_narrower_declared_scope() -> None:
    assert not MutationScope(worktree_root=ROOT, allowed_paths=["src/"]).is_path_allowed(ROOT)
