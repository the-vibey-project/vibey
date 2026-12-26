# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import functools
from typing import TYPE_CHECKING, Annotated, Final
from uuid import UUID

import typer

from vibey.cli.engine.services.interfaces.ledger_search_support_interface import (
    LedgerSearchSupportInterface,
)
from vibey.cli.engine.services.time_bound_parser import TimeBoundParser
from vibey.domain.engine.services.ledger_query import LedgerQuery

if TYPE_CHECKING:
    from vibey.cli.engine.services.ledger_search_command import LedgerSearchCommand
    from vibey.cli.engine.services.ledger_search_presenter import LedgerSearchPresenter


class LedgerSearchSupport(LedgerSearchSupportInterface):
    """`vibey ledger search`: find ledger records by id, digest, actor, time, kind or text.

    Sub-doctrine 7.a (the searchable ledger, #137): an operator's search over one
    project's ledger, or over every project a deployment holds with `--all-projects`,
    every criterion applied by Postgres. The human
    reading comes first -- one line per event, oldest first, then a line that says how
    many matched and whether older matches were cut -- and `--json` is the machine
    reading of the same result, second, never shaping the human one (doctrine 7).

    Everything the searcher typed is checked before a connection is opened, so a typo
    is a usage error (exit 2) even when the database is unreachable.
    """

    DEFAULT_DIGEST_WIDTH: Final = 12

    """How many hex characters of a digest the human line shows. Enough to tell two
payloads apart at a glance; `--json` always carries the full digest."""

    @classmethod
    @functools.cache
    def time_bounds(cls) -> TimeBoundParser:
        return TimeBoundParser()

    @classmethod
    @functools.cache
    def presenter(cls) -> LedgerSearchPresenter:
        from vibey.cli.engine.services.ledger_search_presenter import LedgerSearchPresenter

        return LedgerSearchPresenter()

    @classmethod
    @functools.cache
    def ledger_search_instance(cls) -> LedgerSearchCommand:
        from vibey.cli.engine.services.ledger_search_command import LedgerSearchCommand

        return LedgerSearchCommand()

    """The command `vibey ledger search` runs. Annotated with the interface so
`mypy --strict` checks the class against its declared seam."""

    @staticmethod
    def ledger_search(
        project_id: Annotated[
            UUID | None, typer.Argument(help="Project to search; defaults to the latest.")
        ] = None,
        event_id: Annotated[UUID | None, typer.Option("--id", help="Exactly this record.")] = None,
        digest: Annotated[
            str | None,
            typer.Option(
                "--digest",
                help="Records whose payload has this full SHA-256 digest. A digest names "
                "a payload, not a record, so several records can match.",
            ),
        ] = None,
        actor: Annotated[
            str | None,
            typer.Option(
                "--actor",
                help="Who produced it: an engine id, a provenance (trusted, agent, "
                f"untrusted), or {LedgerQuery.SELF_ACTOR!r} for events vibey wrote itself.",
            ),
        ] = None,
        since: Annotated[
            str | None,
            typer.Option("--since", help="Produced at or after this ISO-8601 time; no zone = UTC."),
        ] = None,
        until: Annotated[
            str | None,
            typer.Option("--until", help="Produced before this ISO-8601 time; no zone = UTC."),
        ] = None,
        kind: Annotated[
            list[str] | None,
            typer.Option(
                "--kind",
                help="Event kind, by name or value, any case. Repeat for any of several. A "
                "kind this vibey does not know (a newer one wrote it) is matched exactly.",
            ),
        ] = None,
        text: Annotated[
            str | None,
            typer.Option("--text", help="Appears in the payload's JSON text, literally, any case."),
        ] = None,
        limit: Annotated[
            int, typer.Option("--limit", "-n", min=1, help="At most this many, the latest matches.")
        ] = LedgerQuery.DEFAULT_SEARCH_LIMIT,
        as_json: Annotated[
            bool, typer.Option("--json", help="Print JSON: every field of every event.")
        ] = False,
        all_projects: Annotated[
            bool,
            typer.Option(
                "--all-projects",
                help="Search every project this deployment holds (7.a). Do not also name a "
                "project.",
            ),
        ] = False,
    ) -> None:
        """Search the ledger by record id, digest, actor, time, kind, or payload text, in one
        project or, with --all-projects, every project."""
        # A module-level function because typer builds a command's options from a
        # plain function's signature. It holds no logic; the command class does.
        query = LedgerSearchSupport.ledger_search_instance().query(
            event_id=event_id,
            digest=digest,
            actor=actor,
            since=since,
            until=until,
            kinds=kind or [],
            text=text,
            limit=limit,
        )
        asyncio.run(
            LedgerSearchSupport.ledger_search_instance().run(
                project_id, query, as_json=as_json, all_projects=all_projects
            )
        )
