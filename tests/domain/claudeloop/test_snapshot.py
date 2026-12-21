# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Domain tests for snapshot ADTs and digests."""

from __future__ import annotations

import pytest

from vibey.domain.claudeloop.services.snapshot_ref import SnapshotRef


def test_schema_version_is_positive() -> None:
    assert SnapshotRef.SNAPSHOT_SCHEMA_VERSION >= 1


def test_digest_is_stable_for_key_order() -> None:
    a = SnapshotRef.digest_payload({"b": 1, "a": 2})
    b = SnapshotRef.digest_payload({"a": 2, "b": 1})
    assert a == b
    assert len(a) == 64


def test_digest_changes_when_value_changes() -> None:
    assert SnapshotRef.digest_payload({"x": 1}) != SnapshotRef.digest_payload({"x": 2})


def test_parse_snapshot_reason() -> None:
    assert SnapshotRef.parse_snapshot_reason(" Started ") == "started"
    with pytest.raises(ValueError, match="invalid snapshot reason"):
        SnapshotRef.parse_snapshot_reason("nope")


def test_reason_sets() -> None:
    assert "status" not in SnapshotRef.IMMUTABLE_REASONS
    assert "manual" in SnapshotRef.BUNDLE_REASONS
    assert "started" not in SnapshotRef.BUNDLE_REASONS
