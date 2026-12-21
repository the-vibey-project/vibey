# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one package cannot drift back to loose typing, nor be strict in config and unchecked in CI.

(Originally per tenant, SP4-B; ADR-0115 folded the tenants into one package and one pyproject.)
Two claims, both read from the declarations rather than from a run:

* the root `pyproject.toml` has a `[tool.mypy]` table saying `strict = true`, and neither that
  table nor any `[[tool.mypy.overrides]]` entry loosens anything beyond the explicit, reasoned
  allow-list;
* the `lint` job of ci.yml runs a real `mypy --strict` over `src/vibey`, the whole package.
"""

import re
import shlex
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"
PACKAGE = "src/vibey"

# Options that loosen mypy when they are explicitly False (strict switches each one on).
LOOSE_WHEN_FALSE = (
    "warn_unused_ignores",
    "disallow_untyped_defs",
    "disallow_incomplete_defs",
    "disallow_untyped_calls",
    "disallow_any_generics",
    "disallow_untyped_decorators",
    "disallow_subclassing_any",
    "check_untyped_defs",
    "no_implicit_optional",
    "warn_return_any",
    "warn_redundant_casts",
    "warn_no_return",
    "strict_equality",
    "extra_checks",
    "warn_unused_configs",
)
# Options that loosen mypy when they are True (or, for the list, non-empty).
LOOSE_WHEN_TRUE = (
    "ignore_errors",
    "ignore_missing_imports",
    "implicit_reexport",
    "allow_untyped_defs",
    "allow_untyped_calls",
    "allow_incomplete_defs",
    "allow_untyped_decorators",
    "allow_subclassing_any",
    "allow_any_generics",
)
# Each entry is (manifest dir, option, the value it may hold, the written reason). It applies to
# the top-level table and to its overrides. Anything not listed here fails. There is no
# exception to `strict = true` itself.
ALLOWED_LOOSENINGS: list[tuple[str, str, Any, str]] = [
    (
        ".",
        "ignore_missing_imports",
        True,
        "asyncpg ships no type stubs and no py.typed marker, so its imports cannot be resolved; "
        "the override is scoped to asyncpg.* alone, never global (pyproject.toml). The same option "
        "is also scoped to the Azure SDK, OpenTelemetry, apscheduler and the adopter's own src.* "
        "modules, which the bootstrap context imports lazily and optionally.",
    ),
    (
        ".",
        "warn_unused_ignores",
        False,
        "the bootstrap context's lazy imports carry `# type: ignore[import-not-found]` for a "
        "downstream environment WITHOUT the optional extras, where the ignore is used; in this "
        "environment they are installed and mypy would call it unused. Scoped to "
        "vibey.infrastructure.bootstrap.* alone, the setting that project held (pyproject.toml).",
    ),
]


def _manifest() -> dict[str, Any]:
    with (REPO / "pyproject.toml").open("rb") as handle:
        return tomllib.load(handle)


def _loosenings(where: str, table: dict[str, Any], label: str) -> list[str]:
    """Every way `table` (the top table or one override) is looser than strict, unallowed."""
    allowed = {(w, opt): value for w, opt, value, _ in ALLOWED_LOOSENINGS if w == where}

    def permitted(option: str) -> bool:
        return (where, option) in allowed and allowed[(where, option)] == table[option]

    found = [o for o in LOOSE_WHEN_FALSE if table.get(o) is False and not permitted(o)]
    found += [o for o in LOOSE_WHEN_TRUE if table.get(o) is True and not permitted(o)]
    if table.get("follow_imports") in {"skip", "silent"}:
        found.append("follow_imports")
    if table.get("disable_error_code"):
        found.append("disable_error_code")
    return [f"{label}:{option}" for option in found]


def _table_problems(where: str, mypy: dict[str, Any] | None) -> list[str]:
    """Why a tenant's `[tool.mypy]` table is not strict; empty when it is."""
    if mypy is None:
        return ["no [tool.mypy] table"]
    problems = [] if mypy.get("strict") is True else ["strict is not true"]
    problems += _loosenings(where, mypy, "mypy")
    for index, override in enumerate(mypy.get("overrides", [])):
        problems += _loosenings(where, override, f"overrides[{index}]")
    return problems


def _segments(command: str) -> list[list[str]]:
    joined = command.replace("\\\n", " ")  # a backslash-continued line is one command
    return [shlex.split(part) for part in re.split(r"&&|\|\||;|\n|\|", joined) if part.strip()]


def _mypy_invocations(command: str) -> list[list[str]]:
    """The arguments of each real `mypy` / `python -m mypy` / `uv run mypy` call in a command."""
    calls = []
    for words in _segments(command):
        if words[:2] == ["uv", "run"]:
            words = [w for w in words[2:] if w != "--no-sync"]
        if words[:3] in (["python", "-m", "mypy"], ["python3", "-m", "mypy"]):
            calls.append(words[3:])
        elif words and words[0] == "mypy":
            calls.append(words[1:])
    return calls


def _checks_the_package(command: str, strict_flag_required: bool) -> bool:
    """True if `command` runs mypy over the package (a path under it, or the configured one)."""
    configured = "packages" in _manifest().get("tool", {}).get("mypy", {})
    for args in _mypy_invocations(command):
        if {"--version", "-V"} & set(args):
            continue
        paths = [a for a in args if not a.startswith("-")]
        if strict_flag_required and "--strict" not in args:
            continue
        if configured or any((REPO / path.rstrip("/")).exists() for path in paths):
            return True
    return False


def _lint_commands() -> list[str]:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return [str(step["run"]) for step in workflow["jobs"]["lint"]["steps"] if step.get("run")]


def test_the_mypy_table_is_strict_and_loosens_nothing_unrecorded() -> None:
    mypy = _manifest().get("tool", {}).get("mypy")
    assert not _table_problems(".", mypy), (
        f"pyproject.toml [tool.mypy] is looser than strict: {_table_problems('.', mypy)}. "
        "Require `strict = true` (no allow-list for that) or record the looser option with a "
        "written reason in ALLOWED_LOOSENINGS."
    )


def test_every_allow_listed_loosening_still_exists_and_has_a_reason() -> None:
    mypy = _manifest()["tool"]["mypy"]
    tables = [mypy, *mypy.get("overrides", [])]
    for where, option, value, reason in ALLOWED_LOOSENINGS:
        assert any(table.get(option) == value for table in tables), (
            f"{where}: stale allow-list entry for {option}"
        )
        assert len(reason.split()) >= 8, f"{where}: {option} needs a real written reason"


def test_the_package_is_checked_in_ci_with_a_real_strict_mypy() -> None:
    commands = _lint_commands()
    assert any(_checks_the_package(c, True) for c in commands), (
        f"the `lint` job of ci.yml runs no real `mypy --strict` over {PACKAGE}. "
        "Strict in config and unchecked in CI is a claim, not a gate."
    )


# ------------------------------------------------------------------ the guard guards itself
# Each mutation below must be caught by the rule it targets; none touches the tree.

STRICT = {"strict": True}


@pytest.mark.parametrize(
    "mutation",
    [
        None,
        {"strict": False},
        {"strict": True, "disallow_untyped_decorators": False},
        {"strict": True, "disallow_subclassing_any": False},
        {"strict": True, "strict_equality": False},
        {"strict": True, "extra_checks": False},
        {"strict": True, "warn_unused_configs": False},
        {"strict": True, "implicit_reexport": True},
        {"strict": True, "follow_imports": "skip"},
        {"strict": True, "follow_imports": "silent"},
        {"strict": True, "ignore_missing_imports": True, "warn_return_any": False},
        {"strict": True, "overrides": [{"module": "x.*", "ignore_errors": True}]},
        {"strict": True, "overrides": [{"module": "x.*", "warn_return_any": False}]},
    ],
)
def test_the_strictness_rule_catches_a_loosened_table(mutation: dict[str, Any] | None) -> None:
    assert _table_problems(".", mutation), f"missed: {mutation}"


def test_the_strictness_rule_accepts_strict_and_the_recorded_asyncpg_override() -> None:
    assert not _table_problems(".", dict(STRICT))
    recorded = {
        "strict": True,
        "overrides": [{"module": "asyncpg.*", "ignore_missing_imports": True}],
    }
    assert not _table_problems(".", recorded)
    assert _table_problems("elsewhere", recorded)  # the allowance is per manifest


@pytest.mark.parametrize(
    "command",
    ["echo skip mypy", "true # mypy src", "mypy --version", "ls mypy_cache"],
)
def test_the_ci_rule_rejects_a_command_that_only_mentions_mypy(command: str) -> None:
    assert not _checks_the_package(command, False)


def test_the_ci_rule_accepts_a_real_invocation_and_demands_strict_when_asked() -> None:
    assert _checks_the_package("uv run mypy --strict src/vibey", True)
    assert _checks_the_package("pip list && python -m mypy src", False)
    # the manifest's `packages = ["vibey"]` makes a bare invocation check the package too
    assert _checks_the_package("python -m mypy", False)
    assert not _checks_the_package("python -m mypy src", True)


def test_a_manifest_with_no_mypy_table_has_no_way_to_pass_without_strict() -> None:
    assert _table_problems(".", None) == ["no [tool.mypy] table"]
