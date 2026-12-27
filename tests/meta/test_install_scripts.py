# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The install and uninstall scripts name exactly what the source builds and ships.

`scripts/uninstall-krypton.sh` hard-codes identifiers so it can run on a machine with no
repository: the app id, the editor extension id, the Python package, the binary and the four
files the Ubuntu tarball installs. Each is checked here against the place it comes from, so a
rename in the source fails CI instead of leaving an uninstaller that silently misses its target.
And neither script may ever uninstall vibey-engine.

Module-level test functions rather than a class with an interface beside it (ADR-0016):
pytest collects `test_*` functions, and the rule is about production code.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
UNINSTALL = (REPO / "scripts" / "uninstall-krypton.sh").read_text(encoding="utf-8")
INSTALL = (REPO / "scripts" / "install.sh").read_text(encoding="utf-8")


def default(name: str, text: str = UNINSTALL) -> str:
    found = re.search(rf'^{name}="\$\{{[A-Z_]+:-([^}}]+)\}}"', text, re.MULTILINE)
    assert found, name
    return found[1]


def test_the_extension_and_package_names_are_the_shipped_ones() -> None:
    # The uninstaller still removes the retired VS Code extension from machines that have it
    # (ADR-0108); its sources are gone, so the id is pinned here, not read from a manifest.
    assert default("EXTENSION_ID") == "the-vibey-project.krypton"
    # The uninstaller still removes the retired `krypton-app` package from machines that have it
    # (ADR-0108); its sources are gone, so the name is pinned here, not read from a pyproject.
    assert default("PYTHON_PACKAGE") == "krypton-app"
    engine = tomllib.loads((REPO / "pyproject.toml").read_text())
    assert default("ENGINE", INSTALL) == engine["project"]["name"]


def test_nothing_ever_uninstalls_vibey_engine() -> None:
    for text in (UNINSTALL, INSTALL):
        assert not re.search(r"uninstall[^\n]*vibey-engine", text)
        assert not re.search(r"uninstall[^\n]*\$ENGINE", text)


FULL_STEP = re.compile(
    r'^\s*(?:capture_)?step (\S+) "[^"]*" vibey (\S+)((?: --?[a-z][a-z-]*)*)', re.MULTILINE
)


def test_every_full_step_is_a_command_and_option_vibey_ships() -> None:
    """`--full` runs vibey's own commands, never a reimplementation, so each one it names
    must exist with each option it passes: a renamed command or flag fails here, not on a
    person's fresh machine."""
    import typer.main

    from vibey.cli.engine.controllers.main import Main

    cli = typer.main.get_command(Main.app)
    steps = FULL_STEP.findall(INSTALL)
    assert [name for name, _, _ in steps] == [
        "postgres",
        "database",
        "migrate",
        "rabbitmq",
        "model",
        "connect",
    ]
    for _, command, options in steps:
        shipped = cli.commands[command]  # type: ignore[attr-defined]
        known = {opt for param in shipped.params for opt in param.opts}
        assert set(options.split()) <= known, (command, options)
    connect = cli.commands["connect"]  # type: ignore[attr-defined]
    assert "--client" in {opt for param in connect.params for opt in param.opts}
    models = cli.commands["models"]  # type: ignore[attr-defined]
    assert "vibey models --default-tag" in INSTALL
    assert "--default-tag" in {opt for param in models.params for opt in param.opts}


def test_the_line_full_reads_is_the_line_vibey_install_database_prints() -> None:
    """The script keeps the `export VIBEY_PG_URL=...` line `vibey install --database` prints;
    that command printing it differently would leave the doctor and the closing lines without it."""
    import vibey.cli.engine.services.local_install_command as local_install

    printed = Path(local_install.__file__).read_text(encoding="utf-8")
    assert 'f"  export VIBEY_PG_URL={names.app_dsn}"' in printed
    assert "s/^ *\\(export VIBEY_PG_URL=[^ ]*\\)$/\\1/p" in INSTALL


def test_the_engine_is_installed_with_the_extras_the_hub_needs() -> None:
    """`vibey serve`, `vibey hub` and the hub `vibey mcp` starts import FastAPI, which is only
    in vibey-engine's `hub` extra, which the installer asks for."""
    engine = tomllib.loads((REPO / "pyproject.toml").read_text())
    assert "hub" in engine["project"]["optional-dependencies"]
    assert 'EXTRAS="${VIBEY_ENGINE_EXTRAS-hub}"' in INSTALL


def test_full_reads_the_owner_dsn_vibey_migrate_reads() -> None:
    from vibey.infrastructure.engine.models.database_endpoints import DatabaseEndpoints

    assert f"${{{DatabaseEndpoints.MIGRATE_ENV}:-}}" in INSTALL


def test_the_closing_hint_points_at_a_guide_the_site_builds() -> None:
    """The install script's last lines name `vibey connect` and the one-sentence page; the page
    exists, is in the site's navigation, and is where the script says it is."""
    page = REPO / "docs" / "guides" / "say-it-in-one-sentence.md"
    assert page.is_file()
    assert "guides/say-it-in-one-sentence.md" in (REPO / "properdocs.yml").read_text()
    assert "guides/say-it-in-one-sentence/" in INSTALL
    assert "vibey connect" in INSTALL
