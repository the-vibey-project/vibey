# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The engine composition root: the bus wiring in `build_app`, and `searxng_serve`'s label."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import vibey.bootstrap.engine.services.bootstrap_support as bootstrap
from tests.infrastructure.test_sovereign_surfaces import _InForcePreparer, _mock_pool
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.bus_config import BusConfig
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.supervisor import Supervisor
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.acp_settings import AcpSettings
from vibey.infrastructure.engine.services.bus_dispatch_adapter import BusDispatchAdapter


def _database(pool: Any) -> tuple[Any, ...]:
    migrator = MagicMock()
    migrator.apply = AsyncMock()
    return (
        patch("asyncpg.create_pool", new=AsyncMock(return_value=pool)),
        patch(
            "vibey.bootstrap.engine.services.postgres_resources_factory.PostgresMigrator",
            **{"from_environ.return_value": migrator},
        ),
        patch(
            "vibey.bootstrap.engine.services.postgres_resources_factory.SchemaPreparer",
            new=_InForcePreparer,
        ),
        patch(
            "vibey.bootstrap.engine.services.bootstrap_support.BootstrapSupport.database_url",
            return_value="postgresql://x",
        ),
    )


def _config(mode: str) -> VibeyConfig:
    return VibeyConfig(
        project=ProjectConfig(name="demo"),
        bus=BusConfig(url="http://bus:15672", username="u", password="p", mode=mode),
    )


async def test_an_asyncpg_pool_that_is_not_created_fails_the_start() -> None:
    a, b, c, d = _database(None)
    with a, b, c, d, pytest.raises(RuntimeError, match="did not create a pool"):
        async with BootstrapSupport.build_app(config=_config("singleton")):
            pass


@pytest.mark.parametrize(("mode", "dispatching"), [("singleton", False), ("hybrid", True)])
async def test_an_explicit_bus_mode_is_used_and_the_weekly_recompute_runs(
    mode: str, dispatching: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The mode is the operator's word, so the cached benchmark is not consulted; the weekly
    recompute starts and, the cache being fresh, finds nothing due."""
    cache_file = tmp_path / "bus-dispatch-benchmark.json"
    cache_file.write_text("{}", encoding="utf-8")
    os.utime(cache_file)
    monkeypatch.setattr(bootstrap, "user_cache_path", lambda _name: tmp_path)
    a, b, c, d = _database(_mock_pool())
    with a, b, c, d:
        async with BootstrapSupport.build_app(config=_config(mode)) as resources:
            await asyncio.sleep(0.05)  # lets the recompute task take its first turn
            assert isinstance(resources.bus.inner, BusDispatchAdapter) is dispatching
    assert cache_file.read_text(encoding="utf-8") == "{}"


def test_searxng_label_follows_the_supervisor_prefix_in_the_persons_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    user_config = tmp_path / "vibey.toml"
    user_config.write_text('[supervisor]\nlabel_prefix = "my.team"\n', encoding="utf-8")
    serve = BootstrapSupport.searxng_serve(
        AcpSettings(), user_config=user_config, unit="dev.vibey.searxng"
    )
    assert serve.run() == 78
    err = capsys.readouterr().err
    assert f"my.team.{Supervisor.SEARXNG}" in err
    assert "dev.vibey.searxng" in err
