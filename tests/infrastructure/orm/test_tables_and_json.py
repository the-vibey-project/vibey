# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Typed table access and one decoder for every JSON column (no database)."""

import pytest
from sqlalchemy import Column, MetaData, Table, Text

from vibey.infrastructure.engine.repositories.interfaces.json_column_interface import (
    JsonColumnInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.orm_tables_interface import (
    OrmTablesInterface,
)
from vibey.infrastructure.engine.repositories.json_column import JsonColumn
from vibey.infrastructure.engine.repositories.orm_models import OrmModels
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


def test_every_mapped_relation_resolves_to_its_table() -> None:
    tables = OrmTables()

    for name in OrmModels.orm_table_names():
        assert tables.table(name).name == name
    assert tables.table("job").c["idempotency_key"].table is tables.table("job")


@pytest.mark.parametrize("name", ["jobs", "not_a_table"])
def test_an_unmapped_name_is_a_key_error_that_says_what_to_do(name: str) -> None:
    with pytest.raises(KeyError, match="OrmModels.orm_table_models"):
        OrmTables().table(name)


def test_only_the_named_relations_are_served_from_the_given_metadata() -> None:
    metadata = MetaData()
    listed = Table("listed", metadata, Column("a", Text))
    Table("unlisted", metadata, Column("a", Text))
    tables = OrmTables(metadata, frozenset({"listed"}))

    assert tables.table("listed") is listed
    with pytest.raises(KeyError):
        tables.table("unlisted")


@pytest.mark.parametrize("value", ['{"a": 1}', b'{"a": 1}', bytearray(b'{"a": 1}'), {"a": 1}])
def test_json_text_and_decoded_json_come_back_the_same(value: object) -> None:
    assert JsonColumn().mapping(value) == {"a": 1}
    assert JsonColumn().decode(value) == {"a": 1}


@pytest.mark.parametrize("value", ["[1]", [1], 3, None])
def test_a_mapping_column_refuses_a_non_object(value: object) -> None:
    with pytest.raises(TypeError):
        JsonColumn().mapping(value)


def test_an_optional_mapping_passes_none_through() -> None:
    assert JsonColumn().optional_mapping(None) is None
    assert JsonColumn().optional_mapping('{"a": 1}') == {"a": 1}


def test_a_sequence_column_refuses_a_non_array() -> None:
    assert JsonColumn().sequence('["x"]') == ["x"]
    assert JsonColumn().sequence(["x"]) == ["x"]
    with pytest.raises(TypeError):
        JsonColumn().sequence("{}")


def test_both_are_their_declared_seams() -> None:
    assert isinstance(OrmTables(), OrmTablesInterface)
    assert isinstance(JsonColumn(), JsonColumnInterface)
