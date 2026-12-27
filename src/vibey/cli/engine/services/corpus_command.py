# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey corpus`: the local, offline corpus DESIGN research can read (ADR-0141).

- `vibey corpus build DUMP --dump-date YYYY-MM-DD` indexes a dump already on this machine.
  vibey downloads nothing: the person fetches the dump.
- `vibey corpus refresh DUMP --dump-date YYYY-MM-DD` brings the index to a newer dump,
  records the change in the ledger and measures it; running it again does nothing. It needs
  the database. Nothing runs it on a schedule.
- `vibey corpus query WORDS` prints the cited packet those words draw from the index.

`build` and `refresh` refuse, before writing, an index that would not fit on disk.

Exit codes: 0 done; 1 refused or unreadable, said on stderr.
"""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from datetime import date
from pathlib import Path
from typing import Annotated, Final

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.corpus_refresh_composition import CorpusRefreshComposition
from vibey.bootstrap.engine.services.interfaces.corpus_refresh_composition_interface import (
    CorpusRefreshCompositionInterface,
)
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.corpus_command_interface import CorpusCommandInterface
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.corpus_config import CorpusConfig
from vibey.domain.engine.models.corpus_source import CorpusSource
from vibey.domain.engine.models.disk_fit_settings import DiskFitSettings
from vibey.domain.engine.models.insufficient_disk_error import InsufficientDiskError
from vibey.domain.engine.models.stale_dump_error import StaleDumpError
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.corpus_location import CorpusLocation
from vibey.infrastructure.engine.services.disk_fit_check import DiskFitCheck


class CorpusCommand(CorpusCommandInterface):
    """Declared by `CorpusCommandInterface`."""

    EXIT_FAILED: Final = 1

    corpus_app = typer.Typer(
        name="corpus",
        no_args_is_help=True,
        help="Build, refresh and query the local, offline corpus (Wikipedia).",
    )

    def __init__(
        self,
        *,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = CliComposition.composed,
        composition: CorpusRefreshCompositionInterface | None = None,
        environ: Mapping[str, str] = os.environ,
        config_path: Path = Path("vibey.toml"),
    ) -> None:
        self._open_app = open_app
        self._composition = composition or CorpusRefreshComposition()
        self._environ = environ
        self._config_path = config_path

    def build(
        self,
        dump: Path,
        *,
        dump_date: str,
        source: CorpusSource = CorpusSource.WIKIPEDIA,
        index: str = "",
    ) -> int:
        try:
            date.fromisoformat(dump_date)
            config = self._config()
            location = CorpusLocation().index(index or config.index, self._disk(config))
            count = location.build(dump, source=source, dump_date=dump_date)
        except (ConfigError, InsufficientDiskError, OSError, ValueError) as error:
            typer.echo(f"corpus not built: {error}", err=True)
            return self.EXIT_FAILED
        typer.echo(f"indexed {count} {source.value} articles")
        return 0

    def refresh(self, dump: Path, *, dump_date: str, index: str = "") -> int:
        try:
            dumped_on = date.fromisoformat(dump_date)
            outcome = asyncio.run(self._refresh(dump, dumped_on, index))
        except (ConfigError, InsufficientDiskError, StaleDumpError, OSError, ValueError) as error:
            typer.echo(f"corpus not refreshed: {error}", err=True)
            return self.EXIT_FAILED
        typer.echo(outcome)
        return 0

    async def _refresh(self, dump: Path, dumped_on: date, index: str) -> str:
        async with self._open_app() as resources:
            config = resources.design_corpus
            refresher = self._composition.refresher(
                resources,
                dump=dump,
                dumped_on=dumped_on,
                index=index or config.index,
                disk=self._disk(config),
            )
            done = await refresher.refresh()
        release = done.release
        if not (done.installed or done.recorded):
            return f"{release.corpus} is already at the dump of {release.dumped_on}; nothing to do"
        changes = [
            word
            for word, happened in (("installed", done.installed), ("recorded", done.recorded))
            if happened
        ]
        return f"{release.corpus} dump of {release.dumped_on}: {' and '.join(changes)}"

    def query(self, words: str, *, index: str = "") -> int:
        try:
            config = self._config()
            packet = asyncio.run(
                CorpusLocation()
                .index(index or config.index)
                .packet(
                    words,
                    max_passages=config.max_passages,
                    budget_chars=config.budget_chars,
                )
            )
        except (ConfigError, OSError, ValueError) as error:
            typer.echo(f"corpus not read: {error}", err=True)
            return self.EXIT_FAILED
        typer.echo(json.dumps(packet.to_payload(), indent=2))
        return 0

    def _config(self) -> CorpusConfig:
        """`[design.corpus]` from `./vibey.toml`, or its defaults when there is none."""
        if not self._config_path.exists():
            return CorpusConfig()
        return ConfigLoader.load_config_from_path(self._config_path, self._environ).design.corpus

    @staticmethod
    def _disk(config: CorpusConfig) -> DiskFitCheck:
        return DiskFitCheck(DiskFitSettings(config.disk_reserve_bytes, config.disk_headroom))

    @staticmethod
    @corpus_app.command("build")
    def build_command(
        dump: Annotated[Path, typer.Argument(help="A MediaWiki XML export, .xml or .xml.bz2.")],
        dump_date: Annotated[str, typer.Option("--dump-date", help="The dump's date, ISO.")],
        source: Annotated[CorpusSource, typer.Option("--source")] = CorpusSource.WIKIPEDIA,
        index: Annotated[str, typer.Option("--index", help="The index file to write.")] = "",
    ) -> None:
        """Index a downloaded dump. vibey downloads nothing itself."""
        raise typer.Exit(
            CorpusCommand().build(dump, dump_date=dump_date, source=source, index=index)
        )

    @staticmethod
    @corpus_app.command("refresh")
    def refresh_command(
        dump: Annotated[Path, typer.Argument(help="A newer MediaWiki XML export.")],
        dump_date: Annotated[str, typer.Option("--dump-date", help="The dump's date, ISO.")],
        index: Annotated[str, typer.Option("--index", help="The index file to refresh.")] = "",
    ) -> None:
        """Bring the corpus to a newer dump and record it in the ledger. Repeating is a no-op."""
        raise typer.Exit(CorpusCommand().refresh(dump, dump_date=dump_date, index=index))

    @staticmethod
    @corpus_app.command("query")
    def query_command(
        words: Annotated[str, typer.Argument(help="What to look up.")],
        index: Annotated[str, typer.Option("--index", help="The index file to read.")] = "",
    ) -> None:
        """Print the cited packet the local corpus holds for WORDS."""
        raise typer.Exit(CorpusCommand().query(words, index=index))
