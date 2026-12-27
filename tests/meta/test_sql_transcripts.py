# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Recorded PostgreSQL answers are current, complete and used (#438)."""

import ast
from pathlib import Path

from tests.fakes.sql_replay import SchemaDigest, SqlTranscript

_TESTS = Path(__file__).resolve().parents[1]
_TRANSCRIPTS = _TESTS / "fixtures" / "sql_transcripts"
_RECORD = "VIBEY_TEST_RECORD_SQL=1 uv run pytest -p no:cacheprovider tests/infrastructure/db"


def _replayed_tests() -> set[str]:
    """The database tests that take the `sql_orm` fixture, by name."""
    return {
        node.name
        for path in (_TESTS / "infrastructure" / "db").glob("test_*.py")
        for node in ast.parse(path.read_text(encoding="utf-8")).body
        if isinstance(node, ast.AsyncFunctionDef)
        and any(argument.arg == "sql_orm" for argument in node.args.args)
    }


def test_every_transcript_matches_the_current_schema() -> None:
    current = SchemaDigest.current()
    stale = [
        path.name
        for path in sorted(_TRANSCRIPTS.glob("*.json"))
        if SqlTranscript.load(path).schema_digest != current
    ]

    assert stale == [], f"the migrations moved under these; re-record with: {_RECORD}"


def test_every_replayed_test_has_one_transcript_and_none_is_orphaned() -> None:
    recorded = {path.stem for path in _TRANSCRIPTS.glob("*.json")}

    assert recorded == _replayed_tests()
    assert recorded
