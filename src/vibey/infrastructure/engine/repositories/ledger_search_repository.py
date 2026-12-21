# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.infrastructure.engine.repositories.interfaces.ledger_search_repository_interface import (
    LedgerSearchRepositoryInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.ledger_search_compiler import LedgerSearchCompiler


class LedgerSearchRepository(LedgerSearchRepositoryInterface):
    """Searching the ledger in Postgres: one query, one parameterised statement.

    Every criterion is a `WHERE` clause and the limit is a `LIMIT`, so a search reads
    the rows it returns plus one -- never the whole project ledger to filter in Python,
    which is what `vibey ledger show` does and what a searchable ledger (sub-doctrine
    7.a) cannot afford once the ledger is large.

    **Nothing a searcher typed reaches the SQL text.** The compiler appends fixed clause
    text and `$n` placeholders; every value -- the free text included -- is bound as a
    parameter. Free text is matched with `ILIKE` against the payload's JSON text, with
    `%`, `_` and the escape character escaped so they match literally.

    What each criterion is served by (migrations/0002_event.sql and 0012):

    | Criterion | Index |
    |---|---|
    | project, newest first | `event_project_seq` |
    | `--id` | the primary key |
    | `--digest` | `event_digest` |
    | `--actor` (an engine) | `event_project_engine` |
    | `--since` / `--until` | `event_project_produced_at` |
    | `--kind` | `event_kind` |
    | `--text` | none -- a scan of the project's rows. `payload::text` cannot use the
      `jsonb_path_ops` GIN index, which answers containment, not substrings. |
    """

    LIKE_ESCAPE: Final = "\\"

    """The `ESCAPE` character for the free-text pattern. SQL syntax, not policy: the
compiler escapes it in the needle so every character a searcher types is literal."""

    @classmethod
    @functools.cache
    def ledger_search_sql(cls) -> LedgerSearchCompiler:
        from vibey.infrastructure.engine.repositories.ledger_search_compiler import (
            LedgerSearchCompiler,
        )

        return LedgerSearchCompiler()

    """The default compiler. Stateless, so one instance serves."""
