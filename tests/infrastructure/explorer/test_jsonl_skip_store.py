# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The skip registry's file only grows, one sorted-key JSON line per skip (#842)."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from vibey.domain.explorer.models.skip_record import SkipRecord
from vibey.infrastructure.explorer.repositories.jsonl_skip_store import JsonlSkipStore

WHEN = datetime(2026, 9, 1, tzinfo=UTC)
URL = "https://codeberg.org/o/r/issues/7"


def test_the_jsonl_store_only_appends_and_survives_a_restart(tmp_path: Path) -> None:
    path = tmp_path / "skips.jsonl"
    JsonlSkipStore(path).append(SkipRecord("o/r", "declines", WHEN, URL))
    first = path.read_bytes()

    JsonlSkipStore(path).append(SkipRecord("o/s", "declines", WHEN, URL))

    assert path.read_bytes().startswith(first)
    assert JsonlSkipStore(path).get("o/r") == SkipRecord("o/r", "declines", WHEN, URL)
    assert (
        first.decode()
        == json.dumps(
            {
                "recorded_at": "2026-09-01T00:00:00+00:00",
                "reason": "declines",
                "repository": "o/r",
                "source_url": URL,
            },
            sort_keys=True,
        )
        + "\n"
    )


@pytest.mark.parametrize(
    "line",
    [
        "not json",
        "[]",
        '{"repository": "o/r"}',
        '{"recorded_at": "2026-09-01T00:00:00", "reason": "x", "repository": "o/r",'
        ' "source_url": "u"}',
        '{"recorded_at": "2026-09-01T00:00:00+00:00", "reason": "x", "repository": 1,'
        ' "source_url": "u"}',
    ],
)
def test_a_malformed_registry_line_is_named(tmp_path: Path, line: str) -> None:
    path = tmp_path / "skips.jsonl"
    JsonlSkipStore(path).append(SkipRecord("o/s", "declines", WHEN, URL))
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")

    with pytest.raises(ValueError) as refused:
        JsonlSkipStore(path).get("o/r")

    assert str(refused.value) == "skip registry line 2 is not a skip record"
