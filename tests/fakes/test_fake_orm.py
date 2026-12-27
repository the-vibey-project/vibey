# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `PostgresOrm` seam's double: scripted results, recorded statements, no database."""

import pytest
from sqlalchemy import literal, select

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)


def test_the_fake_is_the_orm_seam() -> None:
    assert isinstance(FakeOrm(), PostgresOrmInterface)


@pytest.mark.parametrize("entry", ["connect", "transaction", "autocommit"])
async def test_scripted_results_come_back_in_order_then_empty(entry: str) -> None:
    orm = FakeOrm(FakeResult([{"n": 1}]), FakeResult(scalar=7, rowcount=3))

    async with getattr(orm, entry)() as conn:
        first = await conn.execute(select(literal(1)))
        second = await conn.execute(select(literal(2)))
        third = await conn.execute(select(literal(3)))

    assert first.mappings().one() == {"n": 1}
    assert (first.mappings().first(), first.all(), first.rowcount) == ({"n": 1}, [{"n": 1}], 1)
    assert (second.scalar(), second.rowcount) == (7, 3)
    assert (third.first(), third.all(), third.rowcount, third.scalar()) == (None, [], 0, None)


def test_one_insists_on_exactly_one_row() -> None:
    with pytest.raises(AssertionError):
        FakeResult().one()
    with pytest.raises(AssertionError):
        FakeResult([{"n": 1}, {"n": 2}]).one()


async def test_statements_are_recorded() -> None:
    orm = FakeOrm(FakeResult(scalar=5))
    first, second = select(literal(1)), select(literal(2))

    async with orm.transaction() as conn:
        assert await conn.scalar(first) == 5
        await conn.execute(second, {"a": 1})
        await conn.commit()
        await conn.rollback()

    assert orm.connection.statements == [first, second]
    assert orm.connection.endings == ["commit", "rollback"]
    assert not orm.connection.in_transaction()


async def test_a_session_is_refused_only_when_opened() -> None:
    orm = FakeOrm()
    unopened = orm.session()

    with pytest.raises(NotImplementedError):
        async with unopened:
            pass


async def test_disposing_is_remembered_and_the_engine_reads_without_raising() -> None:
    orm = FakeOrm()

    assert orm.engine is not None
    assert not orm.disposed
    await orm.dispose()
    assert orm.disposed
