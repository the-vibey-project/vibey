# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey serve` composed over the in-memory app, with nothing listening (#443)."""

import asyncio
from pathlib import Path

import httpx
import pytest

from tests.cli.test_serve_cli import Advertiser, Driven, Names
from tests.fakes.app import InMemoryApp
from tests.fakes.orm import FakeDriver
from vibey.cli.engine.services.serve import Serve
from vibey.cli.engine.services.serve_command import ServeCommand
from vibey.infrastructure.engine.controllers.ledger_announcements import LedgerAnnouncements


class _Listening(FakeDriver):
    async def close(self) -> None:
        return None


async def _connect() -> _Listening:
    return _Listening()


class _Unannounced:
    def names(self, bound: str) -> frozenset[str]:
        return frozenset({"studio.local"})


def _command(
    tmp_path: Path, server: Driven, toml: str, advertiser: Advertiser, names: object
) -> ServeCommand:
    state = tmp_path / "state"
    (tmp_path / "vibey.toml").write_text(f"[hub]\nstate_dir = '{state}'\n{toml}")
    server.state = state
    return ServeCommand(
        open_app=InMemoryApp().open_app,
        factory=Serve.deferred_hub_app(),
        server=server,
        names=names,  # type: ignore[arg-type]
        config_path=lambda: tmp_path / "vibey.toml",
        advertiser=advertiser,
        announcements=lambda: LedgerAnnouncements(_connect),
    )


@pytest.mark.parametrize(
    ("toml", "host", "names", "announced"),
    [
        ("", None, Names(), 0),
        ("lan = true\n", "192.168.1.20", Names(), 1),
        ("lan = true\nagent_scopes = []\n", "studio.local", _Unannounced(), 0),
    ],
)
def test_the_hub_serves_and_announces_only_a_declared_lan(
    toml: str, host: str | None, names: object, announced: int, tmp_path: Path
) -> None:
    got: list[httpx.Response] = []

    async def drive(client: httpx.AsyncClient, token: str) -> None:
        auth = {"authorization": f"Bearer {token}"}
        got.append(await client.get("/api/v1/projects", headers=auth))

    server, advertiser = Driven(drive), Advertiser()
    command = _command(tmp_path, server, toml, advertiser, names)

    asyncio.run(command.run(host=host, port=None))

    assert got[0].status_code == 200
    assert len(advertiser.adverts) == advertiser.closed == announced
    assert (tmp_path / "state" / "agent.token").exists() is ("agent_scopes" not in toml)
    assert not (tmp_path / "state" / "serving.json").exists()
