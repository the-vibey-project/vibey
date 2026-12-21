# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The default research skill set and the shipped research plugin cannot drift (SP-LOOPS Phase 7).

The bundle names plugins (`DEFAULT_RESEARCH_PLUGINS`), and the answer to "which research skills
does a new install have" is whatever those plugins ship. `DEFAULT_RESEARCH_SKILLS` writes that
answer down, so adding, renaming or removing a skill folder fails here until the declaration,
the plugin's README and the skill's own frontmatter name agree. The operator decided on
2026-12-18 that `research-weekly-pull-request` is part of the set.
"""

import re
from pathlib import Path

import pytest

from vibey.capabilities.runners.models.defaults import Defaults

TENANT = Path(__file__).resolve().parents[2] / "plugins"
FRONTMATTER_NAME = re.compile(r"^name:\s*(\S+)\s*$", re.MULTILINE)


def _shipped_skill_folders() -> set[str]:
    folders: set[str] = set()
    for plugin in Defaults.DEFAULT_RESEARCH_PLUGINS:
        skills = TENANT / plugin / "skills"
        assert skills.is_dir(), f"{skills} is missing; the default plugin moved"
        folders |= {path.parent.name for path in skills.glob("*/SKILL.md")}
    return folders


def test_the_declared_set_is_sorted_and_free_of_duplicates() -> None:
    assert list(Defaults.DEFAULT_RESEARCH_SKILLS) == sorted(set(Defaults.DEFAULT_RESEARCH_SKILLS))


def test_the_declared_set_is_exactly_the_skills_the_default_plugins_ship() -> None:
    assert set(Defaults.DEFAULT_RESEARCH_SKILLS) == _shipped_skill_folders()


def test_the_weekly_pull_request_skill_is_in_the_set() -> None:
    assert "research-weekly-pull-request" in Defaults.DEFAULT_RESEARCH_SKILLS


@pytest.mark.parametrize("skill", Defaults.DEFAULT_RESEARCH_SKILLS)
def test_each_skill_names_itself_by_its_folder(skill: str) -> None:
    folders = [
        TENANT / plugin / "skills" / skill / "SKILL.md"
        for plugin in Defaults.DEFAULT_RESEARCH_PLUGINS
    ]
    (path,) = [folder for folder in folders if folder.is_file()]
    match = FRONTMATTER_NAME.search(path.read_text(encoding="utf-8"))
    assert match is not None, f"{path} has no `name:` line"
    assert match.group(1) == skill


@pytest.mark.parametrize("plugin", Defaults.DEFAULT_RESEARCH_PLUGINS)
def test_the_plugin_readme_lists_every_declared_skill(plugin: str) -> None:
    readme = (TENANT / plugin / "README.md").read_text(encoding="utf-8")
    for skill in Defaults.DEFAULT_RESEARCH_SKILLS:
        assert f"**{skill}**" in readme, f"{plugin}/README.md does not list {skill}"
