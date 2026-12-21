# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.services.interfaces.ledger_record_interface import LedgerRecordInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.ledger_record_codec import LedgerRecordCodec


class LedgerRecord(LedgerRecordInterface):
    """A ledger event as a JSON object: one mapping, written one way and read back one way.

    The handoff ledger (`<worktree>/.vibey/handoff/ledger.jsonl`, written by
    `infrastructure/ledger/full_ledger_writer.py`) and the published shard (`vibey ledger
    export`, sub-doctrine 7.a) carry the same object per event: every stored field, ids as
    strings, enums as their values, `produced_at` in ISO-8601. This module is that object,
    so the two files cannot drift apart and a reader of either needs one parser.

    Reading is strict because the object may come from a file anyone could have edited --
    a shard is committed to a repository and read by a site build that trusts nothing it
    did not check. A missing field, an unknown one, a wrong type, an unknown enum value, a
    malformed id or a time without a zone is refused with the field's name, never guessed.
    """

    RECORD_FIELDS: Final = frozenset(
        {
            "event_id",
            "project_id",
            "cycle",
            "phase",
            "seq",
            "kind",
            "engine_id",
            "job_id",
            "causation_id",
            "correlation_id",
            "provenance",
            "produced_at",
            "payload",
            "digest",
        }
    )

    """Every field a record carries. The same set `LedgerEvent` stores, by name."""

    @classmethod
    @functools.cache
    def ledger_records(cls) -> LedgerRecordCodec:
        from vibey.domain.engine.services.ledger_record_codec import LedgerRecordCodec

        return LedgerRecordCodec()

    """The codec every ledger file shares. Annotated with the interface so `mypy --strict`
checks the class against its declared seam; stateless, so one instance serves."""
