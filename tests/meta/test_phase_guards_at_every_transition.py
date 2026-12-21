# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A phase guard is a guard only where `evaluate_transition` runs before the move.

`domain/engine/services/phase_support.py` holds a guard for twelve edges, `_guard_build_to_review` among them. A guard
decides nothing until a caller assembles its `TransitionEvidence` and calls `evaluate_transition`;
`ProjectStore.transition` is a bare compare-and-set that never reads one. Verified 2026-12-19: only
`design_acceptance` (DESIGN to BUILD or VISUAL_DESIGN), `visual_acceptance` (VISUAL_DESIGN to BUILD)
and `abandonment` call it. Every other guarded edge -- BUILD to REVIEW above all -- moves on the
caller's own condition (for BUILD to REVIEW, "no unsettled BUILD job remains"), so the guard's
integration, acceptance-criteria and savepoint evidence is not consulted in production.

This test is a ratchet, not a fix: it records exactly which call sites move a guarded edge without
`evaluate_transition`, so a NEW site cannot bypass a guard unnoticed, and wiring one up fails the
test until its entry is removed. Wiring BUILD to REVIEW needs evidence nothing in `application/`
assembles yet (`integration_green`, `criteria_with_passing_tests`, `build_savepoint_exists`); it is
named, not faked, here.
"""

from __future__ import annotations

import ast
from pathlib import Path

from vibey.domain.engine.services.phase_support import PhaseSupport

SRC = Path(__file__).resolve().parents[2] / "src" / "vibey"

KNOWN_UNGUARDED: frozenset[tuple[str, str, str]] = frozenset(
    {
        ("application/engine/services/build_integrate_handler.py", "BUILD", "REVIEW"),
        (
            "application/engine/services/deploy_acceptance_handler.py",
            "DEPLOY_DESIGN",
            "DEPLOY_EXECUTE",
        ),
        (
            "application/engine/services/deploy_execute_handler.py",
            "DEPLOY_EXECUTE",
            "DEPLOY_REVIEW",
        ),
        ("application/engine/services/deploy_review_routing_handler.py", "DEPLOY_REVIEW", "DONE"),
        ("application/engine/services/deploy_review_routing_handler.py", "DEPLOY_REVIEW", "*"),
        ("application/engine/services/review_deployment_choice_handler.py", "REVIEW", "DONE"),
        ("application/engine/services/review_publish_handler.py", "REVIEW", "DONE"),
        ("application/engine/services/review_triage_handler.py", "REVIEW", "*"),
    }
)
"""(file, from, to) where `to` is `*` when the target is a variable. Shrink it; never grow it."""


def _phase_name(node: ast.expr | None) -> str | None:
    if isinstance(node, ast.Attribute) and ast.unparse(node.value) == "Phase":
        return node.attr
    return None


def _unguarded_moves() -> set[tuple[str, str, str]]:
    guarded = {(a.name, b.name) for a, b in PhaseSupport._GUARDS}
    found: set[tuple[str, str, str]] = set()
    for path in SRC.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "evaluate_transition" in text:
            continue
        for node in ast.walk(ast.parse(text)):
            if not (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in {"transition", "transition_on"}
            ):
                continue
            keywords = {k.arg: k.value for k in node.keywords}
            start = _phase_name(keywords.get("expected"))
            if start is None or "to" not in keywords:
                continue
            end = _phase_name(keywords["to"])
            edges = {(start, end)} if end else {(a, b) for a, b in guarded if a == start}
            if any(edge in guarded for edge in edges):
                found.add((path.relative_to(SRC).as_posix(), start, end or "*"))
    return found


def test_no_new_call_site_moves_a_guarded_edge_without_evaluating_its_guard() -> None:
    assert _unguarded_moves() <= KNOWN_UNGUARDED, (
        "a call site moves a guarded phase edge without `evaluate_transition`; assemble the "
        f"evidence and evaluate the guard first: {sorted(_unguarded_moves() - KNOWN_UNGUARDED)}"
    )


def test_a_site_that_now_evaluates_its_guard_leaves_the_known_list() -> None:
    assert _unguarded_moves() >= KNOWN_UNGUARDED, (
        "these sites no longer bypass a guard (or no longer exist); remove them from "
        f"KNOWN_UNGUARDED: {sorted(KNOWN_UNGUARDED - _unguarded_moves())}"
    )


def test_the_build_to_review_guard_is_still_unwired_and_says_so() -> None:
    """The headline: BUILD to REVIEW is bypassed today. Wiring it is the fix; this fails then."""
    assert (
        "application/engine/services/build_integrate_handler.py",
        "BUILD",
        "REVIEW",
    ) in _unguarded_moves()
