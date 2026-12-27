# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ``vibey-skills`` command line, driven against a small hermetic marketplace."""

from __future__ import annotations

import contextlib
import importlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.application.skills.test_context_engine import _skill
from tests.infrastructure.bootstrap.composition_roots.skills.test_package_facade import (
    make_marketplace,
)
from vibey.bootstrap.skills.services.skill import Skill
from vibey.cli.skills.services.cli_support import CliSupport
from vibey.domain.engine.models.vibey_version import VibeyVersion


class CliTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo = make_marketplace(self.base / "repo")
        patcher = patch.multiple(Skill, _PACKAGE_DIR=self.base / "none", _REPO_ROOT=self.repo)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.dest = self.base / "dest"

    def run_cli(self, args: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = CliSupport.main(args)
        return code, out.getvalue(), err.getvalue()


class ListTests(CliTestCase):
    def test_list_all(self) -> None:
        code, out, _ = self.run_cli(["list"])
        self.assertEqual(code, 0)
        self.assertIn("alpha  (1.0.0, x, 2 skills)", out)
        self.assertIn("beta  (2.0.0, 1 skill)", out)
        self.assertIn("  - three", out)
        self.assertNotIn("First skill.", out)
        self.assertIn("2 plugins, 3 skills", out)
        self.assertIn("Run 'vibey-skills list --plugin <name>'", out)

    def test_list_one_plugin_shows_descriptions(self) -> None:
        code, out, _ = self.run_cli(["list", "--plugin", "alpha"])
        self.assertEqual(code, 0)
        self.assertIn("First skill.", out)
        self.assertIn("1 plugin, 2 skills", out)
        self.assertNotIn("Run 'vibey-skills list --plugin", out)

    def test_list_unknown_plugin(self) -> None:
        code, out, err = self.run_cli(["list", "--plugin", "nope"])
        self.assertEqual((code, out), (1, ""))
        self.assertIn("no such plugin 'nope'", err)
        self.assertIn("alpha, beta", err)

    def test_list_json(self) -> None:
        code, out, _ = self.run_cli(["list", "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["version"], "9.9.9")
        names = [p["name"] for p in payload["plugins"]]
        self.assertEqual(names, ["alpha", "beta"])
        self.assertEqual(payload["plugins"][0]["skills"][0]["name"], "one")

    def test_list_json_falls_back_to_the_package_version(self) -> None:
        manifest = self.repo / ".claude-plugin" / "marketplace.json"
        manifest.write_text(json.dumps({"plugins": []}), encoding="utf-8")
        code, out, _ = self.run_cli(["list", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"version": VibeyVersion.CURRENT, "plugins": []})


class InstallTests(CliTestCase):
    def test_requires_a_plugin_or_all(self) -> None:
        code, _, err = self.run_cli(["install"])
        self.assertEqual(code, 1)
        self.assertIn("name at least one plugin", err)

    def test_unknown_plugin(self) -> None:
        code, _, err = self.run_cli(["install", "zzz", "--dest", str(self.dest)])
        self.assertEqual(code, 1)
        self.assertIn("unknown plugin(s): zzz", err)

    def test_install_named_plugin_copies_directories(self) -> None:
        code, out, _ = self.run_cli(["install", "beta", "--dest", str(self.dest)])
        self.assertEqual(code, 0)
        self.assertIn("copied 1 skill(s)", out)
        self.assertTrue((self.dest / "three" / "SKILL.md").is_file())
        self.assertFalse((self.dest / "three").is_symlink())

    def test_install_all_then_skip_existing_then_force(self) -> None:
        code, out, _ = self.run_cli(["install", "--all", "--dest", str(self.dest)])
        self.assertEqual(code, 0)
        self.assertIn("copied 3 skill(s)", out)
        marker = self.dest / "one" / "local-edit.txt"
        marker.write_text("mine", encoding="utf-8")

        code, out, _ = self.run_cli(["install", "--all", "--dest", str(self.dest)])
        self.assertEqual(code, 0)
        self.assertNotIn("copied", out)
        self.assertIn("3 skill(s) already present, skipped: one, three, two", out)
        self.assertTrue(marker.exists())

        code, out, _ = self.run_cli(["install", "alpha", "--force", "--dest", str(self.dest)])
        self.assertEqual(code, 0)
        self.assertIn("copied 2 skill(s)", out)
        self.assertFalse(marker.exists())

    def test_partial_skip_reports_both_lines(self) -> None:
        self.run_cli(["install", "beta", "--dest", str(self.dest)])
        code, out, _ = self.run_cli(["install", "--all", "--dest", str(self.dest)])
        self.assertEqual(code, 0)
        self.assertIn("copied 2 skill(s)", out)
        self.assertIn("1 skill(s) already present, skipped: three", out)

    def test_link_mode_symlinks_and_force_replaces_links_files_and_directories(self) -> None:
        code, out, _ = self.run_cli(["install", "beta", "--link", "--dest", str(self.dest)])
        self.assertEqual(code, 0)
        self.assertIn("linked 1 skill(s)", out)
        link = self.dest / "three"
        self.assertTrue(link.is_symlink())
        # --force over an existing symlink, a regular file, and a real directory
        self.run_cli(["install", "beta", "--link", "--force", "--dest", str(self.dest)])
        self.assertTrue(link.is_symlink())
        link.unlink()
        link.write_text("a file", encoding="utf-8")
        self.run_cli(["install", "beta", "--force", "--dest", str(self.dest)])
        self.assertTrue(link.is_dir())
        self.run_cli(["install", "beta", "--link", "--force", "--dest", str(self.dest)])
        self.assertTrue(link.is_symlink())

    def test_nothing_to_install(self) -> None:
        manifest = self.repo / ".claude-plugin" / "marketplace.json"
        manifest.write_text(json.dumps({"plugins": [{"name": "gamma"}]}), encoding="utf-8")
        code, _, err = self.run_cli(["install", "gamma", "--dest", str(self.dest)])
        self.assertEqual(code, 1)
        self.assertIn("nothing to install", err)

    def test_dry_run_writes_nothing(self) -> None:
        self.run_cli(["install", "beta", "--dest", str(self.dest)])
        code, out, _ = self.run_cli(["install", "--all", "--dry-run", "--dest", str(self.dest)])
        self.assertEqual(code, 0)
        self.assertIn("dry run", out)
        self.assertIn("copy:", out)
        self.assertIn("skip (already present): three", out)
        self.assertIn("2 skill(s) would be copied, 1 skipped", out)
        self.assertFalse((self.dest / "one").exists())

    def test_dry_run_with_force_and_link_announces_replacement(self) -> None:
        self.run_cli(["install", "beta", "--dest", str(self.dest)])
        code, out, _ = self.run_cli(
            ["install", "beta", "--dry-run", "--force", "--link", "--dest", str(self.dest)]
        )
        self.assertEqual(code, 0)
        self.assertIn("replace (--force) and link:", out)
        self.assertIn("1 skill(s) would be linked, 0 skipped", out)

    def test_refuses_to_write_outside_the_destination(self) -> None:
        escaping = Skill("alpha", "../evil", "d", self.repo / "x" / "SKILL.md")
        with patch.object(Skill, "iter_skills", return_value=iter([escaping])):
            code, _, err = self.run_cli(["install", "alpha", "--dest", str(self.dest)])
        self.assertEqual(code, 1)
        self.assertIn("refusing to write outside", err)

    def test_resolve_within_accepts_the_base_itself_and_children(self) -> None:
        self.dest.mkdir()
        self.assertEqual(CliSupport._resolve_within(self.dest, "."), self.dest.resolve())
        self.assertEqual(CliSupport._resolve_within(self.dest, "kid"), self.dest.resolve() / "kid")
        with self.assertRaises(ValueError):
            CliSupport._resolve_within(self.dest, "..")


class PathAndParserTests(CliTestCase):
    def test_path_and_marketplace(self) -> None:
        code, out, _ = self.run_cli(["path"])
        self.assertEqual((code, out.strip()), (0, str(self.repo / "plugins")))
        code, out, _ = self.run_cli(["marketplace"])
        self.assertEqual((code, out.strip()), (0, str(self.repo)))

    def test_no_command_prints_help(self) -> None:
        code, out, _ = self.run_cli([])
        self.assertEqual(code, 1)
        self.assertIn("usage: vibey-skills", out)

    def test_version_flag(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as exit_:
            CliSupport.main(["--version"])
        self.assertEqual(exit_.exception.code, 0)
        self.assertIn(VibeyVersion.CURRENT, out.getvalue())

    def test_missing_marketplace_is_a_clean_error(self) -> None:
        empty = self.base / "empty"
        empty.mkdir()
        with patch.multiple(Skill, _PACKAGE_DIR=empty, _REPO_ROOT=empty):
            code, out, err = self.run_cli(["path"])
        self.assertEqual((code, out), (1, ""))
        self.assertIn("vibey-skills: vibey-skills: could not locate the marketplace", err)

    def test_broken_pipe_exits_quietly(self) -> None:
        with patch.object(Skill, "plugins_root", side_effect=BrokenPipeError):
            code, out, err = self.run_cli(["path"])
        self.assertEqual((code, out, err), (0, "", ""))

    def test_deprecated_alias_warns_then_delegates(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = CliSupport.deprecated_alias_main(["path"])
        self.assertEqual(code, 0)
        self.assertEqual(err.getvalue().strip(), CliSupport.DEPRECATED_ALIAS_WARNING)
        self.assertEqual(out.getvalue().strip(), str(self.repo / "plugins"))


class IndexCommandTests(unittest.TestCase):
    """index / search / packet / evaluate wiring, with a corpus the test controls."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.plugins = self.base / "plugins"
        _skill(
            self.plugins,
            "quality",
            "pytest-skill",
            metadata="mandatory_sections:\n  - Safety\n",
            body="## Safety\n\nUse isolated databases.\n\n## Steps\n\nRun pytest in parallel.\n",
        )
        self.index = self.base / "index"

    def run_cli(self, args: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with (
            patch(
                "vibey.bootstrap.skills.services.skill.Skill.plugins_root",
                return_value=self.plugins,
            ),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = CliSupport.main(args)
        return code, out.getvalue(), err.getvalue()

    def test_inspect_plain_and_json(self) -> None:
        self.run_cli(["index", "build", "--output", str(self.index)])
        code, out, _ = self.run_cli(["index", "inspect", str(self.index)])
        self.assertEqual(code, 0)
        self.assertIn("skill_count: 1", out)
        code, out, _ = self.run_cli(["index", "inspect", str(self.index), "--json"])
        self.assertEqual(json.loads(out)["skill_count"], 1)

    def test_search_plain_output(self) -> None:
        self.run_cli(["index", "build", "--output", str(self.index)])
        code, out, _ = self.run_cli(["search", "pytest parallel", "--index", str(self.index)])
        self.assertEqual(code, 0)
        self.assertIn("quality/pytest-skill", out)

    def test_packet_exit_code_two_when_the_budget_cannot_hold_mandatory_text(self) -> None:
        path = self.plugins / "quality/skills/pytest-skill/SKILL.md"
        path.write_text(
            path.read_text().replace("Use isolated databases.", "must " * 5000), encoding="utf-8"
        )
        self.run_cli(["index", "build", "--output", str(self.index)])
        request = self.base / "request.json"
        request.write_text(
            json.dumps({"objective": "pytest", "required_skills": ["pytest-skill"]}),
            encoding="utf-8",
        )
        packet, manifest = self.base / "p.md", self.base / "p.json"
        code, _, _ = self.run_cli(
            [
                "packet",
                "--request",
                str(request),
                "--index",
                str(self.index),
                "--budget",
                "1000",
                "--output",
                str(packet),
                "--manifest",
                str(manifest),
            ]
        )
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(manifest.read_text())["status"], "budget_insufficient")

    def test_evaluate_exit_codes(self) -> None:
        self.run_cli(["index", "build", "--output", str(self.index)])
        for heading, expected in (("Safety", 0), ("Missing heading", 2)):
            cases = [
                {
                    "request": {"objective": "isolated databases safety"},
                    "expected_skills": ["pytest-skill"],
                    "mandatory_headings": [heading],
                }
            ] * 50
            path = self.base / "cases.json"
            path.write_text(json.dumps(cases), encoding="utf-8")
            with self.subTest(heading=heading):
                code, out, _ = self.run_cli(
                    ["evaluate", "--cases", str(path), "--index", str(self.index), "--top-k", "5"]
                )
                self.assertEqual(code, expected)
                self.assertEqual(json.loads(out)["case_count"], 50)

    def test_bad_json_request_is_a_clean_error(self) -> None:
        bad = self.base / "bad.json"
        bad.write_text("{nope", encoding="utf-8")
        code, _, err = self.run_cli(
            [
                "packet",
                "--request",
                str(bad),
                "--output",
                str(self.base / "o"),
                "--manifest",
                str(self.base / "m"),
            ]
        )
        self.assertEqual(code, 1)
        self.assertIn("vibey-skills:", err)


class MainModuleTests(unittest.TestCase):
    """There is no `python -m` entry; the console scripts name a class method (ADR-0117)."""

    def test_console_script_entry_points_return_main_status(self) -> None:
        for entry in (CliSupport.main, CliSupport.deprecated_alias_main):
            with self.subTest(entry=entry.__name__):
                out = io.StringIO()
                with (
                    patch("sys.argv", ["vibey-skills", "path"]),
                    contextlib.redirect_stdout(out),
                    contextlib.redirect_stderr(io.StringIO()),
                ):
                    status = entry(["path"])
                self.assertEqual(status, 0)
                self.assertTrue(out.getvalue().strip())

    def test_importing_the_module_runs_nothing(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            importlib.reload(importlib.import_module("vibey.cli.skills.services.cli_support"))
        self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
