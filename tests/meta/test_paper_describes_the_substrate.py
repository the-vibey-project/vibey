# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey#1625: the paper's queue, engine-family and validation sections name the substrate.

Each of the three sections states, at a cutoff of its own, what ADR-0044 and sub-doctrines
8.b, 8.c and 8.d require and how much of it is merged. A rewrite that drops one of them
fails here.

A module-level test function (ADR-0016): pytest collects `test_*` functions.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

PAPER = Path(__file__).resolve().parents[2] / "docs/paper.md"
NAMED = {
    "Queue semantics": ("ADR-0044", "8.c"),
    "The engine family": ("8.b", "8.c", "8.d", "ADR-0044", "ADR-0107"),
    "Validation": ("ADR-0044", "ADR-0107", "8.c"),
}


@pytest.mark.parametrize("section", NAMED)
def test_the_section_names_the_substrate_at_a_cutoff(section: str) -> None:
    text = PAPER.read_text(encoding="utf-8")
    _, found, rest = text.partition(f"\n## {section}\n")
    assert found, f"docs/paper.md has no section {section!r}"
    body = rest.split("\n## ", 1)[0]

    assert [name for name in NAMED[section] if name not in body] == []
    assert re.search(r"`develop` at `[0-9a-f]{9}`", body), "no cutoff of its own"
