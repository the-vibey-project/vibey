# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from uuid import UUID

from vibey.domain.engine.models.actor import Actor
from vibey.domain.engine.models.actor_scope import ActorScope
from vibey.domain.engine.services.interfaces.ledger_query_interface import LedgerQueryInterface
from vibey.infrastructure.engine.models.search_statement import SearchStatement
from vibey.infrastructure.engine.repositories.interfaces.ledger_search_compiler_interface import (
    LedgerSearchCompilerInterface,
)


class LedgerSearchCompiler(LedgerSearchCompilerInterface):
    """Turns a `LedgerQuery` into one statement over the `event` table.

    A `project_id` of None is every project the deployment holds. `seq` is not a global
    order, so that form orders by time, then project, then `seq`.
    """

    def compile(
        self, project_id: UUID | None, query: LedgerQueryInterface, *, fetch: int
    ) -> SearchStatement:
        from vibey.infrastructure.engine.repositories.ledger_search_repository import (
            LedgerSearchRepository,
        )

        args: list[object] = []

        def bind(value: object) -> str:
            # A closure rather than a method: it exists only to number the
            # placeholders of the one statement being built, in `args`.
            args.append(value)
            return f"${len(args)}"

        where: list[str] = []
        order = "seq DESC"
        if project_id is None:
            order = "produced_at DESC, project_id ASC, seq DESC"
        else:
            where.append(f"project_id = {bind(project_id)}")
        if query.event_id is not None:
            where.append(f"event_id = {bind(query.event_id)}")
        if query.digest is not None:
            where.append(f"digest = {bind(query.digest)}")
        if query.actor is not None:
            where.append(self._actor(query.actor, bind))
        if query.since is not None:
            where.append(f"produced_at >= {bind(query.since)}")
        if query.until is not None:
            where.append(f"produced_at < {bind(query.until)}")
        if query.kinds:
            kinds = sorted(kind.value for kind in query.kinds)
            where.append(f"kind = ANY({bind(kinds)}::text[])")
        if query.text is not None:
            pattern = bind(self.contains_pattern(query.text))
            where.append(
                f"payload::text ILIKE {pattern} ESCAPE '{LedgerSearchRepository.LIKE_ESCAPE}'"
            )
        # B608 below: only fixed clause text and $n placeholders are joined here,
        # every value is in `args`. Bandit cannot see that from the string shape.
        clause = f" WHERE {' AND '.join(where)}" if where else ""
        sql = f"SELECT * FROM event{clause} ORDER BY {order} LIMIT {bind(fetch)}"  # nosec B608
        return SearchStatement(sql=sql, args=tuple(args))

    @staticmethod
    def contains_pattern(needle: str) -> str:
        """An `ILIKE` pattern matching `needle` anywhere, every character literal."""
        from vibey.infrastructure.engine.repositories.ledger_search_repository import (
            LedgerSearchRepository,
        )

        escaped = (
            needle.replace(
                LedgerSearchRepository.LIKE_ESCAPE, LedgerSearchRepository.LIKE_ESCAPE * 2
            )
            .replace("%", LedgerSearchRepository.LIKE_ESCAPE + "%")
            .replace("_", LedgerSearchRepository.LIKE_ESCAPE + "_")
        )
        return f"%{escaped}%"

    @staticmethod
    def _actor(actor: Actor, bind: Callable[[object], str]) -> str:
        if actor.scope is ActorScope.SELF:
            return "engine_id IS NULL"
        if actor.scope is ActorScope.ENGINE:
            return f"engine_id = {bind(actor.name)}"
        return f"provenance = {bind(actor.name)}::provenance"
