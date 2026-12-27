# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from uuid import UUID

import typer

from vibey.application.engine.services.interfaces.ledger_search_interface import (
    LedgerSearchInterface,
)
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.ledger_search_command_interface import (
    LedgerSearchCommandInterface,
)
from vibey.cli.engine.services.interfaces.ledger_search_presenter_interface import (
    LedgerSearchPresenterInterface,
)
from vibey.cli.engine.services.interfaces.time_bound_parser_interface import (
    TimeBoundParserInterface,
)
from vibey.domain.engine.models.invalid_ledger_query import InvalidLedgerQuery
from vibey.domain.engine.models.ledger_search_result import LedgerSearchResult
from vibey.domain.engine.services.interfaces.actor_resolver_interface import ActorResolverInterface
from vibey.domain.engine.services.interfaces.event_kind_resolver_interface import (
    EventKindResolverInterface,
)
from vibey.domain.engine.services.interfaces.ledger_query_interface import LedgerQueryInterface
from vibey.domain.engine.services.ledger_query import LedgerQuery


class LedgerSearchCommand(LedgerSearchCommandInterface):
    """Checks the options, resolves the project, searches, prints."""

    def __init__(
        self,
        *,
        actors: ActorResolverInterface = LedgerQuery.actors(),
        kinds: EventKindResolverInterface = LedgerQuery.event_kinds(),
        bounds: TimeBoundParserInterface | None = None,
        presenter: LedgerSearchPresenterInterface | None = None,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = CliComposition.composed,
    ) -> None:
        from vibey.cli.engine.services.ledger_search_support import LedgerSearchSupport

        if bounds is None:
            bounds = LedgerSearchSupport.time_bounds()
        if presenter is None:
            presenter = LedgerSearchSupport.presenter()
        self._actors = actors
        self._kinds = kinds
        self._bounds = bounds
        self._presenter = presenter
        self._open_app = open_app

    def query(
        self,
        *,
        event_id: UUID | None,
        digest: str | None,
        actor: str | None,
        since: str | None,
        until: str | None,
        kinds: list[str],
        text: str | None,
        limit: int,
    ) -> LedgerQuery:
        try:
            return LedgerQuery(
                event_id=event_id,
                digest=digest,
                actor=None if actor is None else self._actors.resolve(actor),
                since=None if since is None else self._bounds.parse(since),
                until=None if until is None else self._bounds.parse(until),
                kinds=frozenset(self._kinds.resolve(label) for label in kinds),
                text=text,
                limit=limit,
            )
        except InvalidLedgerQuery as exc:
            # A usage error, exit 2 -- the same code typer gives its own checks.
            raise typer.BadParameter(str(exc)) from exc

    async def run(
        self,
        project_id: UUID | None,
        query: LedgerQueryInterface,
        *,
        as_json: bool,
        all_projects: bool = False,
    ) -> None:
        if all_projects and project_id is not None:
            raise typer.BadParameter("--all-projects searches every project; do not also name one")
        # To stderr, so `--json` stays one parseable document on stdout.
        for note in self._presenter.kind_notes(query.kinds):
            typer.echo(note, err=True)
        names: dict[UUID, str] | None = None
        async with self._open_app() as resources:
            searcher: LedgerSearchInterface = resources.ledger_search
            if all_projects:
                # No project is resolved: an empty deployment has nothing to match,
                # which is an answer, not an error.
                target = None
                result = await searcher.search_all(query)
                names = await self._names(resources, result)
            else:
                target = await self._project(resources, project_id)
                result = await searcher.search(target, query)
        if as_json:
            typer.echo(self._presenter.machine(target, result))
        else:
            typer.echo("\n".join(self._presenter.human(result, projects=names)))

    @staticmethod
    async def _names(resources: AppResources, result: LedgerSearchResult) -> dict[UUID, str]:
        """Each matched project's name, one lookup a project; an id's first eight
        characters for a project that has no row."""
        names: dict[UUID, str] = {}
        for project_id in dict.fromkeys(event.project_id for event in result.events):
            project = await resources.projects.get(project_id)
            names[project_id] = str(project_id)[:8] if project is None else project.name
        return names

    @staticmethod
    async def _project(resources: AppResources, project_id: UUID | None) -> UUID:
        if project_id is None:
            latest = await resources.projects.get_latest()
            if latest is None:
                typer.echo("no projects found; create one with `vibey new` first")
                raise typer.Exit(1)
            return latest.project_id
        if await resources.projects.get(project_id) is None:
            typer.echo(f"unknown project {project_id}")
            raise typer.Exit(1)
        return project_id
