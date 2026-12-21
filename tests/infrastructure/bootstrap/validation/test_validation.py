# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.validation``."""

from __future__ import annotations

import pytest

from vibey.infrastructure.bootstrap.contracts.message_schema import MessageSchema
from vibey.infrastructure.bootstrap.models.field_rule import FieldRule
from vibey.infrastructure.bootstrap.models.invalid_message_error import InvalidMessageError
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.validation import Validation


@pytest.fixture(autouse=True)
def _reset() -> None:
    Counters._reset_counters()


def test_rejects_non_dict() -> None:
    schema = MessageSchema(fields=(FieldRule(name="x"),))
    with pytest.raises(InvalidMessageError):
        Validation.validate_message(["not", "a", "dict"], schema)


def test_rejects_missing_required() -> None:
    schema = MessageSchema(fields=(FieldRule(name="correlation_id"),))
    with pytest.raises(InvalidMessageError, match="missing required"):
        Validation.validate_message({}, schema)


def test_rejects_path_traversal() -> None:
    schema = Validation.queue_message_schema(
        required_fields=("correlation_id",),
        path_field="blob_path",
    )
    with pytest.raises(InvalidMessageError, match=r"forbidden substring '\.\.'"):
        Validation.validate_message(
            {"correlation_id": "x", "blob_path": "good/../etc/passwd"},
            schema,
        )


def test_rejects_url_scheme() -> None:
    schema = Validation.queue_message_schema(
        required_fields=("correlation_id",),
        path_field="blob_path",
    )
    with pytest.raises(InvalidMessageError, match=r"forbidden substring '://'"):
        Validation.validate_message(
            {"correlation_id": "x", "blob_path": "https://evil/etc"},
            schema,
        )


def test_enforces_prefix() -> None:
    schema = Validation.queue_message_schema(
        required_fields=("correlation_id",),
        path_field="blob_path",
        path_required_prefix="reports/",
    )
    with pytest.raises(InvalidMessageError, match="must start with 'reports/'"):
        Validation.validate_message(
            {"correlation_id": "x", "blob_path": "other/x.pdf"},
            schema,
        )


def test_accepts_valid() -> None:
    schema = Validation.queue_message_schema(
        required_fields=("correlation_id",),
        path_field="blob_path",
        path_required_prefix="reports/",
    )
    out = Validation.validate_message(
        {"correlation_id": "abc", "blob_path": "reports/x.pdf"},
        schema,
    )
    assert out["correlation_id"] == "abc"


def test_bumps_counter_on_rejection() -> None:
    schema = MessageSchema(
        fields=(FieldRule(name="x"),),
        counter_namespace="my_queue",
    )
    with pytest.raises(InvalidMessageError):
        Validation.validate_message({}, schema)
    assert Counters.counter_snapshot().get("my_queue.rejected.schema", 0) == 1


def test_non_raising_mode_returns_empty_dict() -> None:
    schema = MessageSchema(fields=(FieldRule(name="x"),))
    out = Validation.validate_message({}, schema, raise_unrecoverable=False)
    assert out == {}


def test_type_check() -> None:
    schema = MessageSchema(fields=(FieldRule(name="n", type=int),))
    with pytest.raises(InvalidMessageError, match="wrong type"):
        Validation.validate_message({"n": "not-an-int"}, schema)


def test_a_non_string_value_of_the_declared_type_passes_without_string_rules() -> None:
    schema = MessageSchema(fields=(FieldRule(name="n", type=int, forbidden_prefixes=("x",)),))
    payload = {"n": 7}
    assert Validation.validate_message(payload, schema) is payload


def test_a_value_matching_none_of_the_forbidden_prefixes_passes() -> None:
    schema = MessageSchema(fields=(FieldRule(name="p", forbidden_prefixes=("tmp/", "/etc/")),))
    assert Validation.validate_message({"p": "data/file.txt"}, schema) == {"p": "data/file.txt"}
    with pytest.raises(InvalidMessageError, match="forbidden prefix"):
        Validation.validate_message({"p": "/etc/passwd"}, schema)


def test_the_queue_schema_without_a_path_field_has_only_the_required_fields() -> None:
    schema = Validation.queue_message_schema(required_fields=("correlation_id", "tenant"))
    assert [rule.name for rule in schema.fields] == ["correlation_id", "tenant"]
    ok = {"correlation_id": "c", "tenant": "t", "anything": "../not-checked"}
    assert Validation.validate_message(ok, schema) == ok
