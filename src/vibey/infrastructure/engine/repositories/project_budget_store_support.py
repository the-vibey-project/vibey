# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Callable, Mapping
from typing import Final

from vibey.infrastructure.engine.repositories.budget_cap_draft_builder import BudgetCapDraftBuilder
from vibey.infrastructure.engine.repositories.interfaces.project_budget_store_support_interface import (
    ProjectBudgetStoreSupportInterface,
)

type CapsParser = Callable[[Mapping[str, object]], tuple[float | None, int | None]]


class ProjectBudgetStoreSupport(ProjectBudgetStoreSupportInterface):
    """Postgres-backed project budgets: a project's caps changed with their history.

    Every change is one transaction that:

    1. locks the project's row `FOR NO KEY UPDATE`, so two changes to one project's caps
       never interleave and each reads the caps the other left. `NO KEY` because only
       `config` and `updated_at` change: the `KEY SHARE` an event or a job takes on the row
       through its foreign key is never blocked, so a running worker keeps writing its
       ledger while a cap changes;
    2. reads the caps from the locked row's config through the brake's own parser, and asks
       the pure planner what the request changes;
    3. writes only the changed keys -- a set cap as a JSON number, a cleared one removed, so
       an uncapped project's config is as if the cap had never been set -- and appends one
       `BudgetCapChanged` event per changed cap on the same connection.

    A request that changes nothing writes nothing, so a replayed change is a no-op. The
    application role holds `SELECT` and `UPDATE` on `project` and `INSERT` on the ledger
    (`ledger_guard.APP_ROLE_GRANTS`), which is everything this needs; the ledger stays
    append-only, and a cap is never changed without its event.
    """

    """Reads `(max_dollars, max_turns)` from a project's config: the brake's own parser."""

    _LOCK_PROJECT: Final = "SELECT * FROM project WHERE id = $1 FOR NO KEY UPDATE"

    _WRITE_CAPS: Final = """
UPDATE project
SET config = (config - $2::text[]) || $3::jsonb, updated_at = now()
WHERE id = $1
RETURNING *
"""

    @classmethod
    @functools.cache
    def budget_cap_drafts(cls) -> BudgetCapDraftBuilder:
        return BudgetCapDraftBuilder()

    """The builder every cap change shares. Stateless, so one instance serves."""
