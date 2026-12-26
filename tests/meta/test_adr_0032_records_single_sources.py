# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey#1600: ADR-0032's amendment names what the single-source guard enforces.

The record and `tests/meta/single_source.toml` must not drift apart: an exception removed
from one is removed from the other in the same change.

A module-level test function (ADR-0016): pytest collects `test_*` functions.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ADR = REPO / "docs/architecture/decisions/0032-the-docs-ship-as-a-paper-and-a-book.md"


def test_the_amendment_names_the_single_sources_and_every_recorded_exception() -> None:
    text = ADR.read_text(encoding="utf-8")
    header, _, _ = text.partition("\n## Context")
    assert "**Amended:**" in header

    _, found, amendment = text.partition("\n## Amendment, 2026-12-26")
    assert found, "ADR-0032 has no amendment section"
    table = tomllib.loads((REPO / "tests/meta/single_source.toml").read_text(encoding="utf-8"))
    recorded = set(table["legacy_papers"]) | set(table["legacy_book_definitions"])

    assert {"docs/paper.md", "properdocs.yml"} <= set(re.findall(r"`([^`]+)`", amendment))
    assert set(re.findall(r"^- `([^`]+)`", amendment, re.MULTILINE)) == recorded
