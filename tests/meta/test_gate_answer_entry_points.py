# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every code path that answers a human gate is classified, and the scoped one checks `spend`.

A gate whose answer spends money needs the `spend` scope (ADR-0067, `domain/hub_scope.py`). Every
remote caller -- the hub's HTTP route, `vibey mcp`'s `vibey_answer_gate`, an editor over ACP and
the hub's chat -- reaches a gate through `HubService.answer_gate`, which is the one place that
reads the gate's kind and options and asks the policy for the scope. This test walks the source
for every call to `GateAnswerService.answer` and fails when a new one appears that is not
classified here, so a new entry point cannot answer a spend gate by being forgotten.

The classification is the contract: `SCOPED` calls answer on behalf of a principal that holds
scopes, and must sit in a function that consults `action_for_gate`; `HOST_LOCAL` calls run as the
host's own process (the command line, the queue's own retry, a timeout or auto-answer the host
declared in its config) and the Kubernetes operator answers from a custom resource whose write
access is the cluster's own RBAC.
"""

from __future__ import annotations

import ast
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src" / "vibey"

SCOPED = {"application/engine/services/hub_service.py": "answer_gate"}
"""File -> the function that answers for a scoped principal."""

HOST_LOCAL = {
    "cli/engine/controllers/main.py": "`vibey answer`: the host's own process, holding the host token",
    "cli/engine/services/retry_command.py": "`vibey retry`: the host's own process",
    "application/engine/services/gate_timeout_sweep.py": "a timeout the project opted into (12.d)",
    "application/engine/services/gate_auto_answer_sweep.py": "an auto-answer the project declared (12.d)",
    "infrastructure/engine/controllers/handlers.py": "the Kubernetes operator: governed by cluster RBAC",
}


def _answering_calls() -> dict[str, set[str]]:
    """File (relative to `src/vibey`) -> the functions that call `<...answers>.answer(`."""
    found: dict[str, set[str]] = {}
    for path in SRC.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            for node in ast.walk(function):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "answer"
                    and "answers" in ast.unparse(node.func.value)
                ):
                    found.setdefault(path.relative_to(SRC).as_posix(), set()).add(function.name)
    return found


def test_every_gate_answering_call_is_classified() -> None:
    found = _answering_calls()
    classified = set(SCOPED) | set(HOST_LOCAL)
    assert set(found) <= classified, (
        f"a new path answers a human gate: {sorted(set(found) - classified)}. If it answers for "
        "a principal that holds scopes, it must authorise on `action_for_gate` (spend); if it "
        "runs as the host, add it to HOST_LOCAL with the reason."
    )
    assert classified <= set(found), (
        f"classified but no longer answering: {sorted(classified - set(found))}; remove it"
    )


def test_the_scoped_answer_asks_the_policy_for_the_gates_scope() -> None:
    for relative, name in SCOPED.items():
        tree = ast.parse((SRC / relative).read_text(encoding="utf-8"))
        [function] = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.AsyncFunctionDef) and node.name == name
        ]
        called = {
            node.func.attr
            for node in ast.walk(function)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        }
        assert "action_for_gate" in called, f"{relative}:{name} must authorise on the gate's kind"
        assert "_authorise" in called
        # The gate's options are what tell the deployment opt-in apart (ADR-0067).
        assert "gate.options" in ast.unparse(function)
        assert _answering_calls()[relative] == {name}, (
            f"{relative} answers a gate outside {name}; every scoped answer must go through it"
        )
