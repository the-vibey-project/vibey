# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Branch coverage for the context engine's validation, ranking and evaluation paths."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests.application.skills.test_context_engine import _skill
from vibey.application.skills.services.context_engine_error import ContextEngineError


def _raw(root: Path, plugin: str, name: str, text: str) -> Path:
    path = root / plugin / "skills" / name / "SKILL.md"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    return path


class FrontmatterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.plugins = Path(self.temp.name) / "plugins"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _manifest(self, text: str) -> dict:
        _raw(self.plugins, "p", "s", text)
        return ContextEngineError.build_manifest(self.plugins)

    def test_missing_frontmatter(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "no frontmatter"):
            self._manifest("# no fence\n")

    def test_unterminated_frontmatter(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "unterminated"):
            self._manifest("---\nname: s\n")

    def test_list_value_not_allowed_for_scalar_key(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "list value is not allowed"):
            self._manifest("---\nname: s\n  - item\n---\n")

    def test_invalid_line_without_colon(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "invalid frontmatter line"):
            self._manifest("---\nname: s\nnonsense\n---\n")

    def test_invalid_key(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "invalid frontmatter key"):
            self._manifest("---\nName: s\n---\n")

    def test_duplicate_key(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "duplicate frontmatter key"):
            self._manifest("---\nname: s\nname: s\n---\n")

    def test_comments_blanks_and_wrapped_description_are_folded(self) -> None:
        manifest = self._manifest(
            "---\n# a comment\n\nname: s\ndescription: first\n  second\n---\n\n## Part\n\nbody\n"
        )
        self.assertEqual(manifest["skills"][0]["description"], "first second")

    def test_missing_description_is_rejected(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "invalid name or description"):
            self._manifest("---\nname: s\n---\n")

    def test_wrong_name_is_rejected(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "invalid name or description"):
            self._manifest("---\nname: other\ndescription: d\n---\n")

    def test_metadata_list_must_be_a_list(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "must be a list"):
            self._manifest("---\nname: s\ndescription: d\ndomains: testing\n---\n")

    def test_unsupported_retrieval_version(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "unsupported retrieval_version"):
            self._manifest("---\nname: s\ndescription: d\nretrieval_version: 2\n---\n")

    def test_content_classes(self) -> None:
        manifest = self._manifest(
            "---\nname: s\ndescription: d\nmandatory_sections:\n  - Rules\n---\n\n"
            "## Rules\n\nr\n\n## Sources\n\ns\n\n## Reference\n\nr\n\n## Examples\n\ne\n\n"
            "## Steps\n\np\n"
        )
        classes = {c["heading"]: c["content_class"] for c in manifest["chunks"]}
        self.assertEqual(
            classes,
            {
                "Rules": "mandatory",
                "Sources": "source",
                "Reference": "reference",
                "Examples": "example",
                "Steps": "procedure",
            },
        )

    def test_empty_valued_list_key_starts_a_list(self) -> None:
        manifest = self._manifest("---\nname: s\ndescription: d\ndomains:\n---\n\n## A\n\nx\n")
        self.assertEqual(manifest["skills"][0]["retrieval"], {"domains": []})


class ManifestRootTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_root_must_exist(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "invalid plugin root"):
            ContextEngineError.build_manifest(self.base / "absent")

    def test_empty_root_has_no_skills(self) -> None:
        (self.base / "plugins").mkdir()
        with self.assertRaisesRegex(ContextEngineError, "no authoritative SKILL.md"):
            ContextEngineError.build_manifest(self.base / "plugins")

    def test_symlinked_skill_file_escapes_the_root(self) -> None:
        outside = self.base / "outside.md"
        outside.write_text("---\nname: s\ndescription: d\n---\n", encoding="utf-8")
        link = self.base / "plugins" / "p" / "skills" / "s" / "SKILL.md"
        link.parent.mkdir(parents=True)
        link.symlink_to(outside)
        with self.assertRaisesRegex(ContextEngineError, "escapes plugin root"):
            ContextEngineError.build_manifest(self.base / "plugins")

    def test_default_root_is_the_packaged_marketplace(self) -> None:
        manifest = ContextEngineError.build_manifest()
        self.assertTrue(manifest["skills"])

    def test_inspect_reports_counts(self) -> None:
        plugins = self.base / "plugins"
        _skill(plugins, "p", "s")
        ContextEngineError.build_index(self.base / "index", plugins)
        report = ContextEngineError.inspect_index(self.base / "index")
        self.assertEqual(report["skill_count"], 1)
        self.assertEqual(report["chunk_count"], 2)

    def test_missing_index_directory(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "does not exist"):
            ContextEngineError.inspect_index(self.base / "nope")

    def test_index_without_database_or_with_bad_manifest(self) -> None:
        plugins = self.base / "plugins"
        _skill(plugins, "p", "s")
        index = self.base / "index"
        ContextEngineError.build_index(index, plugins)
        (index / "index.sqlite3").unlink()
        with self.assertRaisesRegex(ContextEngineError, "database is missing"):
            ContextEngineError.inspect_index(index)
        (index / "manifest.json").write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(ContextEngineError, "manifest schema"):
            ContextEngineError.inspect_index(index)
        (index / "manifest.json").write_text("{not json", encoding="utf-8")
        with self.assertRaisesRegex(ContextEngineError, "invalid index manifest"):
            ContextEngineError.inspect_index(index)


class RequestValidationTests(unittest.TestCase):
    def test_rejections(self) -> None:
        cases = [
            ([], "JSON object"),
            ({"schema_version": 2}, "schema_version"),
            ({"paths": "a"}, "list of strings"),
            ({"paths": [1]}, "list of strings"),
            ({"objective": 5}, "must be a string"),
            ({"maximum_context_tokens": "x"}, "budget must be"),
            ({"maximum_context_tokens": 5}, "budget must be"),
            ({"ranking_mode": "neural"}, "only deterministic"),
        ]
        for request, message in cases:
            with self.subTest(request=request), self.assertRaisesRegex(ContextEngineError, message):
                ContextEngineError.validate_request(request)  # type: ignore[arg-type]

    def test_forward_compatibility_drops_unknown_fields(self) -> None:
        clean = ContextEngineError.validate_request(
            {"objective": "x", "future": 1, "compatibility_mode": "forward-1"}, budget=2000
        )
        self.assertNotIn("future", clean)
        self.assertEqual(clean["maximum_context_tokens"], 2000)

    def test_list_fields_are_redacted(self) -> None:
        clean = ContextEngineError.validate_request({"commands": ["run token=abc123"]})
        self.assertEqual(clean["commands"], ["run token=[REDACTED]"])


class SearchAndPacketTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.plugins = self.base / "plugins"
        _skill(
            self.plugins,
            "alpha",
            "alpha-skill",
            description="Use when configuring widgets.",
            metadata="mandatory_sections:\n  - Rules\n",
            body="## Rules\n\nAlways frobnicate widgets.\n\n## Steps\n\nFrobnicate widgets daily.\n",
        )
        _skill(
            self.plugins,
            "beta",
            "beta-skill",
            description="Use when configuring widgets differently.",
            body="## Steps\n\nFrobnicate widgets weekly.\n\n## Extra\n\n" + "filler " * 800 + "\n",
        )
        self.index = self.base / "index"
        ContextEngineError.build_index(self.index, self.plugins)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_limit_validation(self) -> None:
        for limit in (0, 501, "3"):
            with self.subTest(limit=limit), self.assertRaisesRegex(ContextEngineError, "limit"):
                ContextEngineError.search(self.index, "widgets", limit=limit)  # type: ignore[arg-type]

    def test_string_request_and_empty_query(self) -> None:
        self.assertTrue(ContextEngineError.search(self.index, "frobnicate widgets"))
        self.assertEqual(ContextEngineError.search(self.index, {"objective": "a !"}), [])

    def test_required_plugin_without_lexical_terms(self) -> None:
        results = ContextEngineError.search(self.index, {"required_plugins": ["alpha"]})
        self.assertEqual({r["plugin"] for r in results}, {"alpha"})
        self.assertIn("required_plugin", results[0]["reasons"])

    def test_required_plugin_filters_other_plugins_and_excluded_skill(self) -> None:
        results = ContextEngineError.search(
            self.index,
            {
                "objective": "frobnicate widgets",
                "required_plugins": ["alpha"],
                "excluded_skills": ["alpha-skill"],
            },
        )
        self.assertEqual(results, [])
        results = ContextEngineError.search(
            self.index,
            {"objective": "frobnicate widgets", "required_skills": ["beta-skill"]},
        )
        self.assertEqual({r["skill"] for r in results}, {"beta-skill"})

    def test_required_plugin_and_string_signal_field(self) -> None:
        results = ContextEngineError.search(
            self.index,
            {"objective": "widgets", "phase": "configuring", "excluded_plugins": ["alpha"]},
        )
        self.assertEqual({r["plugin"] for r in results}, {"beta"})
        self.assertTrue(any("signal:configuring" in r["reasons"] for r in results))

    def test_packet_activates_required_plugin_and_reports_budget_omissions(self) -> None:
        markdown, packet = ContextEngineError.compile_packet(
            self.index,
            {"objective": "frobnicate widgets", "required_plugins": ["alpha", "beta"]},
            budget=1_000,
        )
        self.assertEqual(packet["status"], "ok")
        self.assertIn("Always frobnicate widgets", markdown)
        self.assertTrue(packet["omitted_chunks"])
        self.assertEqual(packet["omitted_chunks"][0]["reason"], "budget")
        self.assertEqual(packet["fallback"], None)

    def test_packet_deduplicates_identical_chunks(self) -> None:
        markdown, packet = ContextEngineError.compile_packet(
            self.index, {"objective": "frobnicate widgets", "required_skills": ["alpha-skill"]}
        )
        ids = [c["id"] for c in packet["included_chunks"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(markdown.count("Always frobnicate widgets"), 1)


class ActivationTests(unittest.TestCase):
    def test_sha256_accepts_bytes_and_text(self) -> None:
        self.assertEqual(ContextEngineError.sha256(b"abc"), ContextEngineError.sha256("abc"))

    def test_ranked_activation_is_capped_and_identical_mandatory_text_is_deduplicated(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            for number in range(5):
                _skill(
                    base / "plugins",
                    f"plug{number}",
                    f"skill-{number}",
                    description="Use when frobnicating widgets.",
                    metadata="mandatory_sections:\n  - Rules\n",
                    body="## Rules\n\nfrobnicate widgets always\n",
                )
            index = base / "index"
            ContextEngineError.build_index(index, base / "plugins")
            markdown, packet = ContextEngineError.compile_packet(
                index, {"objective": "frobnicate widgets"}
            )
            self.assertEqual(packet["status"], "ok")
            self.assertEqual(markdown.count("frobnicate widgets always"), 1)


class EvaluateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        plugins = self.base / "plugins"
        _skill(plugins, "alpha", "alpha-skill", body="## Rules\n\nfrobnicate widgets\n")
        self.index = self.base / "index"
        ContextEngineError.build_index(self.index, plugins)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _cases(self, cases: object) -> Path:
        path = self.base / "cases.json"
        path.write_text(json.dumps(cases), encoding="utf-8")
        return path

    def _good(self, **extra: object) -> dict:
        return {"request": {"objective": "frobnicate widgets"}, **extra}

    def test_top_k_validation(self) -> None:
        for top_k in (0, 101, "x"):
            with self.subTest(top_k=top_k), self.assertRaisesRegex(ContextEngineError, "top_k"):
                ContextEngineError.evaluate(self.index, self.base / "c.json", top_k=top_k)  # type: ignore[arg-type]

    def test_unreadable_or_malformed_cases(self) -> None:
        with self.assertRaisesRegex(ContextEngineError, "invalid evaluation cases"):
            ContextEngineError.evaluate(self.index, self.base / "absent.json")
        with self.assertRaisesRegex(ContextEngineError, "at least 50"):
            ContextEngineError.evaluate(self.index, self._cases({"a": 1}))
        with self.assertRaisesRegex(ContextEngineError, "at least 50"):
            ContextEngineError.evaluate(self.index, self._cases([self._good()]))

    def test_case_shape_errors(self) -> None:
        filler = [self._good() for _ in range(49)]
        bad = [
            ("no request object", {"request": "x"}),
            ("invalid expected_skills", self._good(expected_skills="x")),
            ("invalid expected_skills", self._good(expected_skills=[1])),
            ("invalid mandatory_headings", self._good(mandatory_headings="x")),
            ("invalid mandatory_headings", self._good(mandatory_headings=[2])),
            ("no request object", 5),
        ]
        for message, case in bad:
            with self.subTest(case=case), self.assertRaisesRegex(ContextEngineError, message):
                ContextEngineError.evaluate(self.index, self._cases([*filler, case]))

    def test_recall_is_computed(self) -> None:
        cases = [
            self._good(id=f"c{i}", expected_skills=["alpha-skill"], mandatory_headings=["Rules"])
            for i in range(50)
        ]
        result = ContextEngineError.evaluate(self.index, self._cases(cases))
        self.assertEqual(result["case_count"], 50)
        self.assertEqual(result["skill_recall"], 1.0)
        self.assertTrue(result["passed_mandatory_recall"])
        self.assertEqual(result["results"][0]["case_id"], "c0")

    def test_failing_recall_and_vacuous_defaults(self) -> None:
        cases = [self._good(expected_skills=["ghost"], mandatory_headings=["Missing"])] * 50
        result = ContextEngineError.evaluate(self.index, self._cases(cases))
        self.assertEqual(result["skill_recall"], 0.0)
        self.assertFalse(result["passed_mandatory_recall"])
        self.assertEqual(result["results"][0]["case_id"], "1")
        vacuous = ContextEngineError.evaluate(self.index, self._cases([self._good()] * 50))
        self.assertEqual(vacuous["skill_recall"], 1.0)
        self.assertEqual(vacuous["mandatory_recall"], 1.0)


if __name__ == "__main__":
    unittest.main()
