# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey corpus`: the local, offline corpus DESIGN research can read (ADR-0139).

- `vibey corpus build DUMP --dump-date YYYY-MM-DD` indexes a dump already on this machine.
  vibey downloads nothing: the person fetches the dump.
- `vibey corpus query WORDS` prints the cited packet those words draw from the index.

Exit codes: 0 done; 1 refused or unreadable, said on stderr.
"""

from __future__ import annotations

import asyncio
import json
from datetime import date
from pathlib import Path
from typing import Annotated, Final

import typer

from vibey.cli.engine.services.interfaces.corpus_command_interface import CorpusCommandInterface
from vibey.domain.engine.models.corpus_config import CorpusConfig
from vibey.domain.engine.models.corpus_source import CorpusSource
from vibey.infrastructure.engine.services.corpus_location import CorpusLocation


class CorpusCommand(CorpusCommandInterface):
    """Declared by `CorpusCommandInterface`."""

    EXIT_FAILED: Final = 1

    corpus_app = typer.Typer(
        name="corpus",
        no_args_is_help=True,
        help="Build and query the local, offline corpus (Wikipedia).",
    )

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
            location = CorpusLocation().index(index)
            count = location.build(dump, source=source, dump_date=dump_date)
        except (OSError, ValueError) as error:
            typer.echo(f"corpus not built: {error}", err=True)
            return self.EXIT_FAILED
        typer.echo(f"indexed {count} {source.value} articles")
        return 0

    def query(self, words: str, *, index: str = "") -> int:
        limits = CorpusConfig()
        try:
            packet = asyncio.run(
                CorpusLocation()
                .index(index)
                .packet(
                    words,
                    max_passages=limits.max_passages,
                    budget_chars=limits.budget_chars,
                )
            )
        except (OSError, ValueError) as error:
            typer.echo(f"corpus not read: {error}", err=True)
            return self.EXIT_FAILED
        typer.echo(json.dumps(packet.to_payload(), indent=2))
        return 0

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
    @corpus_app.command("query")
    def query_command(
        words: Annotated[str, typer.Argument(help="What to look up.")],
        index: Annotated[str, typer.Option("--index", help="The index file to read.")] = "",
    ) -> None:
        """Print the cited packet the local corpus holds for WORDS."""
        raise typer.Exit(CorpusCommand().query(words, index=index))
