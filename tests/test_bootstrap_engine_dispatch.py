# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The composition root wires hybrid engine dispatch per project (ADR-0079)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.engine_dispatch_service import EngineDispatchService
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.vibey_version import VibeyVersion
from vibey.infrastructure.engine.services.local_engine_settings import LocalEngineSettings

NOW = datetime(2026, 10, 3, tzinfo=UTC)


def _project(config: dict[str, object]) -> ProjectRecord:
    return ProjectRecord(
        project_id=uuid4(),
        name="p",
        repo_path=Path("/w/p"),
        phase=Phase.BUILD,
        cycle=1,
        max_cycles=3,
        config=config,
        created_at=NOW,
        updated_at=NOW,
    )


def _adapters(*engines: EngineId) -> dict[EngineId, Any]:
    return {engine: object() for engine in engines}


def test_resources_without_a_store_keep_todays_selection() -> None:
    resources: Any = SimpleNamespace(clock=object())
    assert (
        BootstrapSupport._engine_dispatch(resources, _project({}), (EngineId.GPTOSSLOOP,), {}, None)
        is None
    )


def test_a_store_wires_the_projects_dispatch_over_the_workers_pool() -> None:
    resources: Any = SimpleNamespace(clock=object(), engine_dispatch_store=object())
    service = BootstrapSupport._engine_dispatch(
        resources,
        _project({"engines": {"mode": "hybrid", "paid_daily_cap": 2}}),
        (EngineId.GPTOSSLOOP, EngineId.QWENLOOP),
        _adapters(EngineId.GPTOSSLOOP, EngineId.QWENLOOP, EngineId.CLAUDELOOP),
        frozenset({EngineId.GPTOSSLOOP, EngineId.CLAUDELOOP}),
        environ={"VIBEY_ENGINES_PAID_DAILY_CAP": "1"},
    )
    assert isinstance(service, EngineDispatchService)
    assert service._local_engines == (EngineId.GPTOSSLOOP,)
    assert service._config.mode == "hybrid" and service._config.paid_daily_cap == 1
    assert service._implementation == f"vibey-engine {VibeyVersion.CURRENT}"


def test_with_no_allow_list_every_configured_local_engine_is_in_the_pool() -> None:
    resources: Any = SimpleNamespace(clock=object(), engine_dispatch_store=object())
    service = BootstrapSupport._engine_dispatch(
        resources,
        _project({}),
        (EngineId.GPTOSSLOOP, EngineId.QWENLOOP),
        _adapters(EngineId.GPTOSSLOOP),
        None,
        environ={},
    )
    assert service is not None and service._local_engines == (EngineId.GPTOSSLOOP,)


def test_a_declared_claudeloop_local_is_not_measured_as_a_local_slot() -> None:
    """It is paid-side (ADR-0137): in the worker's preflight list, never in dispatch's."""
    resources: Any = SimpleNamespace(clock=object(), engine_dispatch_store=object())
    engines = (EngineId.GPTOSSLOOP, EngineId.CLAUDELOOP_LOCAL)
    service = BootstrapSupport._engine_dispatch(
        resources, _project({}), engines, _adapters(*engines), None, environ={}
    )
    assert service is not None and service._local_engines == (EngineId.GPTOSSLOOP,)


@pytest.mark.parametrize(
    ("config", "allow_list", "expected"),
    [
        ({}, None, {EngineId.GPTOSSLOOP}),
        ({}, frozenset({EngineId.GPTOSSLOOP}), set()),
        ({"engines": {"enabled": ["gptossloop"]}}, None, set()),
        ({"engines": {"mode": "hybrid"}}, None, set()),
        ({"engines": {"mode": "auto"}}, None, {EngineId.GPTOSSLOOP}),
    ],
)
def test_a_switched_on_engine_stands_by_unless_something_chooses_it(
    config: dict[str, object],
    allow_list: frozenset[EngineId] | None,
    expected: set[EngineId],
) -> None:
    """ADR-0143: `--engines`, `[engines].enabled` and hybrid dispatch each choose it."""
    environ = {"VIBEY_FEATURE_GPTOSSLOOP": "1"}
    local = LocalEngineSettings(environ=environ, config=config)
    standby = BootstrapSupport._standby_engines(_project(config), local, allow_list, environ)
    assert standby == expected
