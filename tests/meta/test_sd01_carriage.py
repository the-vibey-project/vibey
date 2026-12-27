# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""SD-01 is carried verbatim by every agent router and every rule tree (#713).

SD-01 §8 binds "every agent it governs"; the operator ruled on 2026-12-26 that this includes
`AGENTS.md`, `GEMINI.md` and the rule trees as well as `CLAUDE.md`. Skill trees load on demand
and carry no copy. The canonical text is read from the doctrine file, never restated here.
"""

from pathlib import Path
from typing import Final

import pytest

from tests.meta.agent_surfaces import (
    AGENT_SURFACE_TREES,
    SD01_RULE_STEM,
    SkillTree,
    TreeLayout,
)

ROOT: Final[Path] = Path(__file__).resolve().parents[2]
SOURCE: Final[Path] = ROOT / "docs/governance/sd-01-counterparties-trust-verification.md"
TITLE: Final[str] = "# Subdoctrine SD-01 — Counterparties, Trust, and Verification"
ROUTERS: Final[tuple[str, ...]] = ("CLAUDE.md", "AGENTS.md", "GEMINI.md")
RULE_TREES: Final[tuple[SkillTree, ...]] = tuple(
    tree for tree in AGENT_SURFACE_TREES if tree.layout is TreeLayout.RULE_FILES
)


def _canon() -> str:
    text = SOURCE.read_text(encoding="utf-8")
    return text[text.index(TITLE) :].rstrip("\n")


@pytest.mark.parametrize("router", ROUTERS)
def test_every_router_carries_sd01_verbatim_exactly_once(router: str) -> None:
    assert (ROOT / router).read_text(encoding="utf-8").count(_canon()) == 1


def test_there_are_rule_trees_to_check() -> None:
    assert {tree.root for tree in RULE_TREES} >= {".cursor/rules", ".agent/rules"}


@pytest.mark.parametrize("tree", RULE_TREES, ids=lambda tree: tree.root)
def test_every_rule_tree_carries_sd01_verbatim_and_always_on(tree: SkillTree) -> None:
    carrier = (ROOT / tree.root / f"{SD01_RULE_STEM}{tree.suffix}").read_text(encoding="utf-8")
    assert _canon() in carrier
    if tree.always_apply:
        assert tree.always_apply in carrier
