# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class Defaults:
    """What a bundle holds when the person has said nothing (SP-LOOPS, design Decisions 1 and 10).

    Constants, not code: the marketplace that ships inside the installed wheel and the research
    methodology plugins every loop gets unless the person's own `[loops]` says otherwise.
    """

    DEFAULT_MARKETPLACE_NAME: Final = "vibey"

    """The marketplace copy that ships in the wheel. The name is reserved: a person-added
marketplace may not take it, so a network source can never stand in for the shipped one."""

    DEFAULT_RESEARCH_PLUGINS: Final[tuple[str, ...]] = ("currency-research",)

    """The research-methodology plugins in the default bundle, all from the shipped marketplace."""

    DEFAULT_RESEARCH_SKILLS: Final[tuple[str, ...]] = (
        "research-currency-audit-method",
        "research-editing-a-reference-skill",
        "research-search-and-source-quality",
        "research-weekly-pull-request",
    )

    """The skills the default research plugins ship, sorted by name. A plugin is the unit a bundle
names, so this tuple does not select anything: it is the declared answer to "which research
skills does a new install have", and `tests/meta/test_default_research_skills_match_the_plugin.py`
fails when it and the shipped plugin's skill folders disagree (SP-LOOPS Phase 7, decided
2026-12-18: `research-weekly-pull-request` is one of them)."""
