# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory shard store and site writer keep what the real ones would write."""

from pathlib import Path

import pytest

from tests.fakes.ledger_publication import InMemoryShardStore, InMemorySiteWriter
from vibey.application.engine.models.invalid_ledger_shard import InvalidLedgerShard
from vibey.application.engine.models.ledger_shard import LedgerShard
from vibey.application.engine.models.ledger_site_plan import LedgerSitePlan
from vibey.infrastructure.engine.repositories.jsonl_shard_store import JsonlShardStore
from vibey.infrastructure.engine.services.static_site_writer import StaticSiteWriter

# The fakes never look inside a shard, so an empty one with a stand-in header will do.
SHARD = LedgerShard(header=object(), records=())  # type: ignore[arg-type]


def test_shard_store_round_trips_and_refuses_a_missing_path(tmp_path: Path) -> None:
    store = InMemoryShardStore()
    missing = tmp_path / "absent.jsonl"

    store.write(SHARD, tmp_path / "shard.jsonl")

    assert store.read(tmp_path / "shard.jsonl") is SHARD
    with pytest.raises(InvalidLedgerShard) as fake:
        store.read(missing)
    with pytest.raises(InvalidLedgerShard) as real:
        JsonlShardStore().read(missing)
    assert str(fake.value) == str(real.value)
    assert not (tmp_path / "shard.jsonl").exists()


def test_site_writer_records_the_last_plan(tmp_path: Path) -> None:
    writer = InMemorySiteWriter()
    first = LedgerSitePlan(shard=SHARD, documents={"a.json": {"n": 1}})
    second = LedgerSitePlan(shard=SHARD, documents={"b/c.json": {"n": 2}})

    writer.write(first, tmp_path)
    writer.write(second, tmp_path)

    assert writer.sites == {tmp_path: second}
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("relative", ["/etc/passwd", "../outside.json", ""])
def test_site_writer_refuses_what_the_real_one_refuses(tmp_path: Path, relative: str) -> None:
    plan = LedgerSitePlan(shard=SHARD, documents={relative: {}})
    writer = InMemorySiteWriter()

    with pytest.raises(InvalidLedgerShard) as fake:
        writer.write(plan, tmp_path)
    with pytest.raises(InvalidLedgerShard) as real:
        StaticSiteWriter().write(plan, tmp_path)

    assert str(fake.value) == str(real.value)
    assert writer.sites == {}
