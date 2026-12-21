# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Golden files for `vibey connect`, one pair per client (ADR-0100, ADR-0108).

For every client id the catalogue knows, the `--dry-run` plan output and the config file that
`--yes` writes are committed under `tests/cli/golden/connect/`, so a change to what vibey
tells a person it will write, or to what it writes into their editor's or chat's config, shows
up as a reviewed diff. The environment is fixed: a temporary home and project folder (printed
as `<HOME>` and `<PROJECT>`), a fake `vibey` launcher, macOS paths and an empty environment.
After an intended change, regenerate and commit the diff with the change:

    VIBEY_UPDATE_GOLDENS=1 uv run pytest tests/cli/test_connect_golden.py
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from vibey.cli.engine.services.connect_command import ConnectCommand
from vibey.domain.engine.services.host_clients import HostClients
from vibey.infrastructure.engine.services.host_installer import HostInstaller

GOLDEN_DIR = Path(__file__).parent / "golden" / "connect"
UPDATE_GOLDENS = "VIBEY_UPDATE_GOLDENS"
FAKE_VIBEY = "/opt/vibey/bin/vibey"
CLIENT_IDS = [spec.client_id for spec in HostClients.host_clients()]


def _installer(root: Path) -> tuple[HostInstaller, Path, Path]:
    home, project = root / "home", root / "project"
    home.mkdir()
    project.mkdir()
    installer = HostInstaller(
        home_dir=lambda: home,
        project_dir=lambda: project,
        platform="darwin",
        which=lambda _name: FAKE_VIBEY,
        python_executable="/usr/bin/python3",
        environ={},
    )
    return installer, home, project


def _normalised(text: str, home: Path, project: Path) -> str:
    """The text with this run's temporary folders replaced by fixed names."""
    return text.replace(str(project), "<PROJECT>").replace(str(home), "<HOME>")


def _matches_golden(name: str, actual: str) -> None:
    golden = GOLDEN_DIR / name
    if os.environ.get(UPDATE_GOLDENS) == "1":
        GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
        golden.write_text(actual, encoding="utf-8")
    assert golden.is_file(), f"{golden} is missing; regenerate it with {UPDATE_GOLDENS}=1"
    assert actual == golden.read_text(encoding="utf-8"), (
        f"`vibey connect` no longer produces {name}. If that is intended, regenerate it with "
        f"{UPDATE_GOLDENS}=1 and commit it with the change."
    )


@pytest.mark.parametrize("client_id", CLIENT_IDS)
def test_the_dry_run_plan_for_each_client_matches_its_golden(
    client_id: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    installer, home, project = _installer(tmp_path)
    ConnectCommand(installer=installer).run(
        clients=[client_id], yes=False, dry_run=True, list_clients=False
    )
    out = capsys.readouterr().out

    _matches_golden(f"{client_id}.dry-run.txt", _normalised(out, home, project))
    assert not any(home.rglob("*")) and not any(project.rglob("*"))  # a dry run writes nothing


@pytest.mark.parametrize("client_id", CLIENT_IDS)
def test_the_config_written_for_each_client_matches_its_golden(
    client_id: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    installer, home, project = _installer(tmp_path)
    (item,) = installer.build_plan([client_id])
    ConnectCommand(installer=installer).run(
        clients=[client_id], yes=True, dry_run=False, list_clients=False
    )
    capsys.readouterr()

    written = Path(item.target_path)
    suffix = written.suffix
    _matches_golden(f"{client_id}.config{suffix}", _normalised(written.read_text(), home, project))
    assert written.is_file() and "vibey" in written.read_text()  # the client now names vibey


def test_the_client_listing_matches_its_golden(capsys: pytest.CaptureFixture[str]) -> None:
    ConnectCommand().run(clients=None, yes=False, dry_run=False, list_clients=True)

    listing = capsys.readouterr().out
    _matches_golden("list.txt", listing)
    assert all(client_id in listing for client_id in CLIENT_IDS)  # every client is listed


def test_every_golden_belongs_to_a_client_the_catalogue_knows() -> None:
    """A removed or renamed client leaves no stale golden behind."""
    expected = {"list.txt"}
    for client_id in CLIENT_IDS:
        expected.add(f"{client_id}.dry-run.txt")
        expected.add(f"{client_id}.config{'.toml' if client_id == 'codex' else '.json'}")
    assert {path.name for path in GOLDEN_DIR.iterdir()} == expected
