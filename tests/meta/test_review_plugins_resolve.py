# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The plugins the review jobs ask for must exist in the marketplace those jobs add.

They asked for `…@vibey-skills` while the repository's one marketplace is `vibey`, so every
fallback review failed at plugin install and posted no verdict.
"""

import json
import re
import tomllib
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]


def _catalog() -> tuple[str, set[str]]:
    manifest = json.loads((_REPO / ".claude-plugin" / "marketplace.json").read_text())
    return manifest["name"], {plugin["name"] for plugin in manifest["plugins"]}


def test_every_configured_review_plugin_is_in_the_marketplace_it_loads() -> None:
    config = tomllib.loads((_REPO / ".vibey-gh.toml").read_text())["pr_automation"]
    marketplace, plugins = _catalog()

    assert config["plugin_marketplaces"] == ["."]
    wanted = [spec.partition("@")[::2] for spec in config["plugins"]]
    assert wanted
    assert [(p, m) for p, m in wanted if m != marketplace or p not in plugins] == []


def test_the_rendered_workflow_asks_for_the_configured_plugins() -> None:
    configured = tomllib.loads((_REPO / ".vibey-gh.toml").read_text())["pr_automation"]["plugins"]
    workflow = (_REPO / ".github" / "workflows" / "pr-review.yml").read_text()

    blocks = re.findall(r"\n +plugins: \|\n((?: +\S+@\S+\n)+)", workflow)

    assert blocks
    assert [block.split() for block in blocks] == [configured] * len(blocks)
