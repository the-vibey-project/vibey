# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The CLI's collaborator fakes (#426)."""

import pytest

from tests.fakes.cli import (
    FakePostgresLocalService,
    FakeSigtermLatch,
    InstantSleep,
    RecordingOperatorRunner,
    RecordingTuiApp,
)
from vibey.infrastructure.engine.models.postgres_status import PostgresStatus


def test_postgres_local_fake_scripts_status_and_failures() -> None:
    status = PostgresStatus(False, False, False, None, "not here")
    fake = FakePostgresLocalService(status)

    assert fake.status() is status
    assert fake.package_manager() is None
    assert fake.tool("psql") is None
    result = fake.install()
    assert (result.ok, result.status, fake.installs) == (True, status, 1)
    fake.fail_install("no package manager")
    failed = fake.install()
    assert (failed.ok, failed.detail, fake.installs) == (False, "no package manager", 2)


def test_tui_app_records_kwargs_and_run() -> None:
    fake = RecordingTuiApp()

    app = fake(playback_speed_hz=2.0)
    assert fake.kwargs == [{"playback_speed_hz": 2.0}]
    assert app.runs == 0


async def test_tui_app_runs_its_state_fetcher() -> None:
    fetched: list[str] = []

    async def fetch() -> None:
        fetched.append("once")

    fake = RecordingTuiApp()
    await fake(state_fetcher=fetch).run_async()

    assert (fetched, fake.runs) == (["once"], 1)


def test_operator_runner_records_the_namespace() -> None:
    fake = RecordingOperatorRunner()

    fake(namespace="vibey")

    assert fake.namespaces == ["vibey"]


async def test_instant_sleep_records() -> None:
    during: list[int] = []

    async def meanwhile() -> None:
        during.append(1)

    sleep = InstantSleep(meanwhile)
    await sleep(5.0)
    await InstantSleep()(1.0)

    assert (sleep.durations, during) == ([5.0], [1])


@pytest.mark.parametrize("fired", [False, True])
def test_sigterm_fake(fired: bool) -> None:
    latch = FakeSigtermLatch(fired=fired)

    assert latch.arm() is True
    latch.release()

    assert (latch.fired, latch.releases) == (fired, 1)
