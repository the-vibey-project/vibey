# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The root pages' "the N skills plugins" matches the plugin member's catalogue.

The one `plugins/` member holds every plugin; the four that carry vibey-gh's own agents are
named `vibey-gh-*`, and the rest are the "skills plugins". The skills context polices its own
counts (`tests/infrastructure/skills/test_catalogue_counts.py`),
but the repository's README and docs index say it too, and nothing read them: when #1430
merged develop, a resolution that kept one side of README.md wholesale put "the 138 skills
plugins" back over #1433's 141, and nothing noticed. This is the check that says so.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
CATALOGUE = REPO / "plugins" / ".claude-plugin" / "marketplace.json"
#: The plugins that are vibey-gh's own rather than skills plugins.
GH_PLUGIN_PREFIX = "vibey-gh-"
#: The repository's own marketplace: every skills plugin and vibey-gh's, from one address.
MARKETPLACE = REPO / ".claude-plugin" / "marketplace.json"
ADVERTISED = ("README.md", "docs/index.md")
COUNT = re.compile(r"the (\d+)\s+skills plugins")
#: `/plugin  # browse all N`: what a reader finds at the repository's marketplace. It said 142
#: while the marketplace held 146, through two plugin additions, before this checked it.
BROWSE_ALL = re.compile(r"# browse all (\d+)")


def _actual(catalogue: Path = CATALOGUE, *, skills_only: bool = False) -> int:
    plugins = json.loads(catalogue.read_text(encoding="utf-8"))["plugins"]
    if skills_only:
        plugins = [p for p in plugins if not p["name"].startswith(GH_PLUGIN_PREFIX)]
    return len(plugins)


@pytest.mark.parametrize("page", ADVERTISED)
def test_each_page_states_the_skills_plugin_count_the_catalogue_holds(page: str) -> None:
    found = COUNT.findall((REPO / page).read_text(encoding="utf-8"))
    assert found, f"{page} no longer says how many skills plugins the marketplace carries"
    assert {int(n) for n in found} == {_actual(skills_only=True)}, (
        page,
        found,
        _actual(skills_only=True),
    )


@pytest.mark.parametrize("page", ADVERTISED)
def test_each_page_states_the_plugin_count_the_repository_marketplace_holds(page: str) -> None:
    found = BROWSE_ALL.findall((REPO / page).read_text(encoding="utf-8"))
    assert found, f"{page} no longer says how many plugins `/plugin` browses"
    assert {int(n) for n in found} == {_actual(MARKETPLACE)}, (page, found, _actual(MARKETPLACE))
