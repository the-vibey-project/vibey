# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The packaged-marketplace facade: root resolution, manifest and SKILL.md discovery."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vibey.bootstrap.skills.services.skill import Skill


def make_marketplace(root: Path) -> Path:
    """Write a tiny marketplace: two real plugins, one without skills, one stray file."""
    (root / ".claude-plugin").mkdir(parents=True)
    (root / ".claude-plugin" / "marketplace.json").write_text(
        json.dumps(
            {
                "metadata": {"version": "9.9.9"},
                "plugins": [
                    {"name": "alpha", "version": "1.0.0", "category": "x", "description": "A"},
                    {"name": "beta", "version": "2.0.0", "description": "B"},
                ],
            }
        ),
        encoding="utf-8",
    )
    plugins = root / "plugins"
    for plugin, skill, text in (
        ("alpha", "one", "---\nname: one\ndescription: First skill.\n---\n\n# one\n"),
        ("alpha", "two", "---\ndescription: 'Quoted'\n---\n"),
        ("beta", "three", "---\nname: three\ndescription: Third\n  wrapped\n---\n"),
    ):
        path = plugins / plugin / "skills" / skill / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")
    (plugins / "alpha" / "skills" / "no-skill-md").mkdir()
    (plugins / "alpha" / "skills" / "stray.txt").write_text("x", encoding="utf-8")
    (plugins / "gamma").mkdir()  # a plugin directory with no skills/ folder
    (plugins / ".hidden").mkdir()
    return root


class MarketplaceRootTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_source_checkout_resolves_to_the_repository_root(self) -> None:
        root = Skill.marketplace_root()
        self.assertTrue((root / ".claude-plugin" / "marketplace.json").is_file())
        self.assertEqual(Skill.plugins_root(), root / "plugins")
        self.assertEqual(
            Skill.marketplace_manifest_path(), root / ".claude-plugin" / "marketplace.json"
        )
        self.assertIn("plugins", Skill.marketplace_manifest())

    def test_packaged_copy_wins_over_the_checkout(self) -> None:
        packaged_dir = self.base / "pkg"
        packaged = make_marketplace(packaged_dir / "marketplace")
        with patch.object(Skill, "_PACKAGE_DIR", packaged_dir):
            self.assertEqual(Skill.marketplace_root(), packaged)

    def test_incomplete_installation_raises(self) -> None:
        empty = self.base / "empty"
        empty.mkdir()
        with (
            patch.object(Skill, "_PACKAGE_DIR", empty),
            patch.object(Skill, "_REPO_ROOT", empty),
            self.assertRaisesRegex(FileNotFoundError, "could not locate the marketplace"),
        ):
            Skill.marketplace_root()


class IterSkillsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = make_marketplace(Path(self.temp.name) / "repo")
        patcher = patch.multiple(
            Skill, _PACKAGE_DIR=Path(self.temp.name) / "none", _REPO_ROOT=self.root
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.temp.cleanup)

    def test_manifest_is_parsed(self) -> None:
        self.assertEqual(Skill.marketplace_manifest()["metadata"]["version"], "9.9.9")

    def test_all_skills_are_sorted_and_described(self) -> None:
        skills = list(Skill.iter_skills())
        self.assertEqual(
            [(s.plugin, s.name) for s in skills],
            [("alpha", "one"), ("alpha", "two"), ("beta", "three")],
        )
        by_name = {s.name: s for s in skills}
        self.assertEqual(by_name["one"].description, "First skill.")
        self.assertEqual(by_name["two"].description, "Quoted")
        self.assertEqual(by_name["three"].description, "Third wrapped")

    def test_plugin_filter(self) -> None:
        self.assertEqual([s.name for s in Skill.iter_skills("beta")], ["three"])
        self.assertEqual(list(Skill.iter_skills("missing")), [])

    def test_skill_directory_is_the_parent_of_skill_md(self) -> None:
        skill = next(Skill.iter_skills("beta"))
        self.assertIsInstance(skill, Skill)
        self.assertEqual(skill.directory, skill.path.parent)
        self.assertEqual(skill.directory.name, "three")


class ParseFrontmatterTests(unittest.TestCase):
    def test_no_frontmatter(self) -> None:
        self.assertEqual(Skill._parse_frontmatter(""), {})
        self.assertEqual(Skill._parse_frontmatter("# title\n"), {})

    def test_unterminated_frontmatter(self) -> None:
        self.assertEqual(Skill._parse_frontmatter("---\nname: x\n"), {})

    def test_scalars_blank_lines_and_wrapping(self) -> None:
        text = "---\nname: x\n\ndescription: one\n  two\nbad key: y\n---\nbody\n"
        self.assertEqual(
            Skill._parse_frontmatter(text), {"name": "x", "description": "one two bad key: y"}
        )

    def test_quotes_are_stripped_only_when_they_match(self) -> None:
        text = '---\na: "q"\nb: \'s\'\nc: "mixed\'\nd: "\n---\n'
        self.assertEqual(
            Skill._parse_frontmatter(text), {"a": "q", "b": "s", "c": "\"mixed'", "d": '"'}
        )

    def test_leading_continuation_without_a_key_is_ignored(self) -> None:
        self.assertEqual(Skill._parse_frontmatter("---\n  orphan\nname: x\n---\n"), {"name": "x"})


if __name__ == "__main__":
    unittest.main()
