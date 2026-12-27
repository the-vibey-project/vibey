# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.actor import Actor
from vibey.domain.engine.models.actor_scope import ActorScope
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.invalid_ledger_query import InvalidLedgerQuery
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.interfaces.actor_resolver_interface import ActorResolverInterface
from vibey.domain.engine.services.ledger_query import LedgerQuery


class ActorResolver(ActorResolverInterface):
    """Resolves a typed actor label to the one reading it names.

    Case-insensitive, surrounding whitespace ignored. Precedence when a label
    could mean two things: the self label, then an engine id, then a provenance.
    The engine and provenance vocabularies are closed enums, so no two of them
    collide today; the order only matters if a deployment picks a self label
    that is also one of theirs, and then the deployment's choice wins.
    """

    def __init__(self, self_name: str = LedgerQuery.SELF_ACTOR) -> None:
        self._self_name = self_name

    @property
    def self_name(self) -> str:
        """The label that means "vibey itself"."""
        return self._self_name

    def resolve(self, label: str) -> Actor:
        needle = label.strip().lower()
        if needle == self._self_name.lower():
            return Actor(ActorScope.SELF, self._self_name)
        for engine in EngineId:
            if needle == engine.value:
                return Actor(ActorScope.ENGINE, engine.value)
        for provenance in Provenance:
            if needle == provenance.value:
                return Actor(ActorScope.PROVENANCE, provenance.value)
        engines = ", ".join(e.value for e in EngineId)
        provenances = ", ".join(p.value for p in Provenance)
        raise InvalidLedgerQuery(
            f"unknown actor {label!r}: expected an engine ({engines}), "
            f"a provenance ({provenances}), or {self._self_name!r} for events "
            "vibey wrote itself"
        )
