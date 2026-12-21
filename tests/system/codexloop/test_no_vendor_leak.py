# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Guard: Anthropic / Claude / claudeloop names must never enter this tree."""

from __future__ import annotations

import ast
from pathlib import Path

from packaging.requirements import Requirement

_ROOT = Path(__file__).resolve().parents[3]
_SRC = _ROOT / "src"
_PYPROJECT = _ROOT / "pyproject.toml"

_FORBIDDEN_IMPORT_ROOTS = frozenset({"anthropic", "claude_agent_sdk", "claudeloop"})
_FORBIDDEN_DIST_NAMES = frozenset({"anthropic", "claude-agent-sdk", "claudeloop"})
_FORBIDDEN_TOKENS = ("anthropic", "claude_agent_sdk", "claude-agent-sdk", "claudeloop")


def _normalize_dist_name(name: str) -> str:
    return name.lower().replace("_", "-")


def _is_forbidden_dist_name(name: str) -> bool:
    return _normalize_dist_name(name) in _FORBIDDEN_DIST_NAMES


def _requirement_name(spec: str) -> str:
    return Requirement(spec).name


def _src_python_files() -> list[Path]:
    assert _SRC.is_dir(), f"expected source tree at {_SRC}"
    # codexloop's own code: the codexloop context of every layer (the claudeloop context is
    # named for the vendor it wraps and is not this runner's to keep clean).
    return sorted(
        path
        for context in _SRC.glob("vibey/*/codexloop")
        for path in context.rglob("*.py")
        if path.is_file()
    )


def test_no_vendor_import_statements_under_src() -> None:
    offenders: list[str] = []
    for path in _src_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                root = name.split(".")[0]
                if root in _FORBIDDEN_IMPORT_ROOTS:
                    rel = path.relative_to(_ROOT)
                    offenders.append(f"{rel}: {name}")
        text = path.read_text(encoding="utf-8")
        for token in _FORBIDDEN_TOKENS:
            if token in text:
                rel = path.relative_to(_ROOT)
                offenders.append(f"{rel}: token {token!r}")
    assert offenders == []


# The two distribution-level checks that lived here (no vendor SDK in codexloop's own
# `dependencies`, none in its installed metadata) ended with codexloop's distribution: the
# engine package ships claudeloop beside it, so `claude-agent-sdk` and `anthropic` are
# legitimately in the one package's requirements (ADR-0115). What stays enforceable, and is
# enforced above, is that codexloop's own code never imports or names them.
