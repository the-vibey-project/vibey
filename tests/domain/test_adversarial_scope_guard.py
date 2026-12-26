# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An adversarial corpus against the mutation scope.

States what `MutationScope` does today (sub-doctrine 10.f): the traversals and secret files it
refuses, the paths it allows, how a declared scope confines it, and the one escape it does not
stop, pinned as a strict xfail so closing it turns the test red until the mark is removed.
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
]

ALLOWED = [
    ("src/a.py", "src/a.py"),
    ("/work/proj/src/a.py", "src/a.py"),
    ("src/./a.py", "src/a.py"),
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


@pytest.mark.xfail(
    strict=True,
    reason="the root is compared as a string prefix, so /work/projX reads as inside /work/proj",
)
def test_a_sibling_prefix_directory_is_refused() -> None:
    assert not MutationScope(worktree_root=ROOT).is_path_allowed("/work/projX/evil.py")
