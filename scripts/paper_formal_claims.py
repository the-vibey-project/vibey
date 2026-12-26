# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whether every formal claim of the research paper is machine-checked or narrowed.

    python scripts/paper_formal_claims.py check [--paper PATH] [--manifest PATH] [--root PATH]

Every `\\begin{theorem}[Name]` and `\\begin{invariant}[Name]` block of the paper must be
listed in `scripts/paper_formal_claims.toml` as either `checked`, naming test functions that
exist under `tests/` (which CI runs), or `narrowed`, giving a `limit` sentence that the paper
itself states. A test reference is `path::name` or `path::Class::method`; the file is parsed,
never imported. What a test asserts is the reviewer's to judge, not this script's.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
import tomllib
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    from scripts.interfaces.paper_formal_claims_interface import PaperFormalClaimsInterface
except ModuleNotFoundError:  # Direct execution keeps the script directory on sys.path.
    from interfaces.paper_formal_claims_interface import (  # type: ignore[import-not-found,no-redef]
        PaperFormalClaimsInterface,
    )

REPO = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class ClaimRow:
    """One verdict: what was judged, where the paper states it, and why it failed."""

    status: str
    name: str
    line: int
    why: str


class PaperFormalClaims(PaperFormalClaimsInterface):
    """Judges the paper's formal blocks against the manifest."""

    BLOCK = re.compile(r"\\begin\{(theorem|invariant)\}\[([^\]]+)\]")
    TEST_ROOT = "tests"

    def __init__(self, paper: Path, manifest: Path, root: Path) -> None:
        self._paper = paper
        self._manifest = manifest
        self._root = root

    def rows(self) -> Sequence[ClaimRow]:
        text = self._paper.read_text(encoding="utf-8")
        blocks = [
            (match[1], match[2], number)
            for number, line in enumerate(text.splitlines(), start=1)
            for match in self.BLOCK.finditer(line)
        ]
        claims = tomllib.loads(self._manifest.read_text(encoding="utf-8")).get("claim", [])
        listed = Counter(claim.get("name") for claim in claims)
        by_name = {claim.get("name"): claim for claim in claims}
        rows = []
        for kind, name, number in blocks:
            if name not in by_name:
                why = "not listed in the manifest"
            elif listed[name] > 1:
                why = "listed twice in the manifest"
            else:
                why = self._judge(by_name[name], kind, self._flat(text))
            rows.append(ClaimRow("FAIL" if why else "PASS", name, number, why))
        named = {name for _, name, _ in blocks}
        rows += [
            ClaimRow("FAIL", str(name), 0, "the paper has no such block")
            for name in listed
            if name not in named
        ]
        if not blocks:
            rows.append(ClaimRow("FAIL", self._paper.name, 0, "no formal block was found"))
        return rows

    def render(self, rows: Sequence[ClaimRow]) -> str:
        return "\n".join(f"{r.status}  {r.name} (line {r.line}) {r.why}".rstrip() for r in rows)

    def exit_code(self, rows: Sequence[ClaimRow]) -> int:
        return 1 if any(row.status == "FAIL" for row in rows) else 0

    def _judge(self, claim: dict[str, Any], kind: str, paper: str) -> str:
        """Why this claim is not accounted for, or an empty string."""
        if claim.get("kind") != kind:
            return f"the manifest's kind is not {kind}"
        status = claim.get("status")
        if status not in ("checked", "narrowed"):
            return "status must be checked or narrowed"
        tests = claim.get("tests", [])
        if status == "checked" and not tests:
            return "a checked claim names no test"
        if status == "narrowed":
            limit = self._flat(str(claim.get("limit", "")))
            if not limit or limit not in paper:
                return "the limit sentence is not in the paper"
        return "; ".join(filter(None, (self._missing(reference) for reference in tests)))

    def _missing(self, reference: str) -> str:
        """Why `reference` names nothing CI runs, or an empty string."""
        path, _, chain = reference.partition("::")
        file = (self._root / path).resolve()
        if not file.is_relative_to((self._root / self.TEST_ROOT).resolve()):
            return f"{reference} is outside {self.TEST_ROOT}/"
        if not file.is_file():
            return f"{path} does not exist"
        body: list[ast.stmt] = ast.parse(file.read_text(encoding="utf-8")).body
        names = chain.split("::")
        for depth, name in enumerate(names):
            found = [node for node in body if self._defines(node, name)]
            if not found or not self._collected(found[0], name, depth == len(names) - 1):
                return f"{reference} names no collected test ({name})"
            body = getattr(found[0], "body", [])
        return ""

    @staticmethod
    def _defines(node: ast.stmt, name: str) -> bool:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            return node.name == name
        return isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in node.targets
        )

    @staticmethod
    def _collected(node: ast.stmt, name: str, last: bool) -> bool:
        """Whether pytest collects it: a `test*` function, or a class with `Test` in its name."""
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            return last and name.startswith("test")
        return "Test" in name

    @staticmethod
    def _flat(text: str) -> str:
        """`text` with every run of white space as one blank, so line wrapping never matters."""
        return " ".join(text.split())

    @classmethod
    def main(cls, argv: Sequence[str] | None = None) -> int:
        parser = argparse.ArgumentParser(description="Judge the paper's formal claims.")
        parser.add_argument("command", choices=["check"])
        parser.add_argument("--paper", type=Path, default=REPO / "docs" / "paper.md")
        parser.add_argument(
            "--manifest", type=Path, default=Path(__file__).resolve().with_suffix(".toml")
        )
        parser.add_argument("--root", type=Path, default=REPO)
        args = parser.parse_args(argv)
        claims = cls(args.paper, args.manifest, args.root)
        rows = claims.rows()
        print(claims.render(rows))
        return claims.exit_code(rows)


if __name__ == "__main__":
    sys.exit(PaperFormalClaims.main())
