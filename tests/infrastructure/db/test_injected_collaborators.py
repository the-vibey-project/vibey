# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Each repository and writer uses a collaborator injected at construction, not its default."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from vibey.infrastructure.engine.repositories.database_role_reconciler import (
    DatabaseRoleReconciler,
)
from vibey.infrastructure.engine.repositories.jsonl_shard_store import JsonlShardStore
from vibey.infrastructure.engine.repositories.postgres_engine_health_repository import (
    PostgresEngineHealthRepository,
)
from vibey.infrastructure.engine.repositories.postgres_gate_notice_store import (
    PostgresGateNoticeStore,
)
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.postgres_job_failure_history import (
    PostgresJobFailureHistory,
)
from vibey.infrastructure.engine.repositories.postgres_job_priority_store import (
    PostgresJobPriorityStore,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_project_abandonment_store import (
    PostgresProjectAbandonmentStore,
)
from vibey.infrastructure.engine.repositories.postgres_project_budget_store import (
    PostgresProjectBudgetStore,
)
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)
from vibey.infrastructure.engine.repositories.postgres_queue_reap_store import (
    PostgresQueueReapStore,
)
from vibey.infrastructure.engine.repositories.postgres_rotation_cursor_repository import (
    PostgresRotationCursorRepository,
)
from vibey.infrastructure.engine.services.static_site_writer import StaticSiteWriter

_STUB: Any = object()

_CASES: list[tuple[Any, tuple[Any, ...], dict[str, Any], dict[str, str]]] = [
    (DatabaseRoleReconciler, (), {"grants": _STUB}, {"grants": "_grants"}),
    (JsonlShardStore, (), {"headers": _STUB}, {"headers": "_headers"}),
    (PostgresEngineHealthRepository, (_STUB,), {"rows": _STUB}, {"rows": "_rows"}),
    (PostgresGateNoticeStore, (_STUB,), {"drafts": _STUB}, {"drafts": "_drafts"}),
    (PostgresHumanGateRepository, (_STUB,), {"drafts": _STUB}, {"drafts": "_drafts"}),
    (PostgresJobFailureHistory, (_STUB,), {"drafts": _STUB}, {"drafts": "_drafts"}),
    (PostgresJobPriorityStore, (_STUB,), {"drafts": _STUB}, {"drafts": "_drafts"}),
    (PostgresLedgerRepository, (_STUB,), {"appender": _STUB}, {"appender": "_appender"}),
    (
        PostgresProjectAbandonmentStore,
        (_STUB,),
        {"projects": _STUB, "drafts": _STUB},
        {"drafts": "_drafts"},
    ),
    (PostgresProjectBudgetStore, (_STUB,), {"drafts": _STUB}, {"drafts": "_drafts"}),
    (
        PostgresProjectRepository,
        (_STUB,),
        {"orm": _STUB, "drafts": _STUB, "rows": _STUB},
        {"drafts": "_drafts", "rows": "_rows"},
    ),
    (PostgresQueueReapStore, (_STUB,), {"drafts": _STUB}, {"drafts": "_drafts"}),
    (PostgresRotationCursorRepository, (_STUB,), {"rows": _STUB}, {"rows": "_rows"}),
    (StaticSiteWriter, (), {"encoder": _STUB}, {"encoder": "_encoder"}),
]


@pytest.mark.parametrize(
    ("cls", "args", "kwargs", "attrs"), _CASES, ids=[case[0].__name__ for case in _CASES]
)
def test_an_injected_collaborator_replaces_the_default(
    cls: Any, args: tuple[Any, ...], kwargs: dict[str, Any], attrs: dict[str, str]
) -> None:
    built = cls(*args, **kwargs)
    for attr in attrs.values():
        assert getattr(built, attr) is _STUB


def test_the_shard_store_keeps_its_header_key(tmp_path: Path) -> None:
    assert JsonlShardStore(headers=_STUB, header_key="h")._header_key == "h"
