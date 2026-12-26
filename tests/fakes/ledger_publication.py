# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ledger search and publication ports in memory.

The search applies each criterion as `LedgerSearchCompiler` states it in SQL, and matches
free text against the payload rendered as PostgreSQL's `jsonb::text` renders it.
"""

import json
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from vibey.application.engine.models.invalid_ledger_shard import InvalidLedgerShard
from vibey.application.engine.models.ledger_shard import LedgerShard
from vibey.application.engine.models.ledger_site_plan import LedgerSitePlan
from vibey.domain.engine.models.actor_scope import ActorScope
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.ledger_search_result import LedgerSearchResult
from vibey.domain.engine.services.interfaces.ledger_query_interface import LedgerQueryInterface
from vibey.infrastructure.engine.services.static_site_writer import StaticSiteWriter


class InMemoryLedgerSearch:
    """Implements `LedgerSearchInterface` over any ledger reader."""

    def __init__(self, ledger: InMemoryLedgerRepository) -> None:
        self._ledger = ledger

    async def search(self, project_id: UUID, query: LedgerQueryInterface) -> LedgerSearchResult:
        events = await self._ledger.all_for_project(project_id)
        matches = [event for event in events if self._matches(event, query)]
        newest = sorted(matches, key=lambda event: event.seq)[-query.limit :]
        return LedgerSearchResult(events=tuple(newest), truncated=len(matches) > query.limit)

    async def search_all(self, query: LedgerQueryInterface) -> LedgerSearchResult:
        matches = [event for event in self._ledger.events if self._matches(event, query)]
        # PostgreSQL compares uuids bytewise, which is `UUID.int` order.
        newest = sorted(
            matches,
            key=lambda event: (event.produced_at, -event.project_id.int, event.seq),
            reverse=True,
        )[: query.limit]
        return LedgerSearchResult(
            events=tuple(reversed(newest)), truncated=len(matches) > query.limit
        )

    @classmethod
    def _matches(cls, event: LedgerEvent, query: LedgerQueryInterface) -> bool:
        if query.event_id is not None and event.event_id != query.event_id:
            return False
        if query.digest is not None and event.digest != query.digest:
            return False
        actor = query.actor
        if actor is not None:
            engine = None if event.engine_id is None else event.engine_id.value
            if actor.scope is ActorScope.SELF:
                if engine is not None:
                    return False
            elif actor.scope is ActorScope.ENGINE:
                if engine != actor.name:
                    return False
            elif event.provenance.value != actor.name:
                return False
        if query.since is not None and event.produced_at < query.since:
            return False
        if query.until is not None and event.produced_at >= query.until:
            return False
        if query.kinds and event.kind.value not in {kind.value for kind in query.kinds}:
            return False
        return query.text is None or query.text.lower() in cls.jsonb_text(event.payload).lower()

    @staticmethod
    def jsonb_text(value: object) -> str:
        """`value` as `jsonb::text` writes it: keys by byte length and then bytes, a space
        after each separator, and numbers without an exponent."""
        render = InMemoryLedgerSearch.jsonb_text
        if isinstance(value, Mapping):
            keys = sorted(value, key=lambda key: (len(key.encode()), key.encode()))
            return "{" + ", ".join(f"{render(k)}: {render(value[k])}" for k in keys) + "}"
        if isinstance(value, list | tuple):
            return "[" + ", ".join(render(item) for item in value) + "]"
        if isinstance(value, float):
            number = Decimal(repr(value))
            # A numeric has no negative zero.
            return format(abs(number) if number == 0 else number, "f")
        return json.dumps(value, ensure_ascii=False)


class InMemoryShardStore:
    """Implements `LedgerShardStoreInterface`; `files` holds what was written."""

    def __init__(self) -> None:
        self.files: dict[Path, LedgerShard] = {}

    def write(self, shard: LedgerShard, path: Path) -> None:
        self.files[path] = shard

    def read(self, path: Path) -> LedgerShard:
        if path not in self.files:
            # The words `JsonlShardStore` uses, the operating system's among them.
            raise InvalidLedgerShard(
                f"cannot read {path}: [Errno 2] No such file or directory: {str(path)!r}"
            )
        return self.files[path]


class InMemorySiteWriter:
    """Implements `LedgerSiteWriterInterface`; `sites` holds the last plan per directory."""

    def __init__(self) -> None:
        self.sites: dict[Path, LedgerSitePlan] = {}

    def write(self, plan: LedgerSitePlan, directory: Path) -> None:
        for relative in plan.documents:
            # The production check itself, so the two can never refuse different paths.
            StaticSiteWriter._target(directory, relative)
        self.sites[directory] = plan
