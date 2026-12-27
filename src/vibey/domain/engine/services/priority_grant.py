# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Iterable

from vibey.domain.engine.models.caller import Caller
from vibey.domain.engine.models.priority_decision import PriorityDecision
from vibey.domain.engine.services.interfaces.priority_grant_interface import PriorityGrantInterface


class PriorityGrant(PriorityGrantInterface):
    """Who may reorder a project's queue.

    The operator is the account that owns the project's reviewed configuration
    (`anchor`): a tangible check -- the uid of the process against the owner of a
    file -- not a claim (SD-01 §2). An automation names itself with a source, which is
    admitted only when the configuration declares it AND the request runs as that same
    account; a declared name is not a credential, and a stranger's process cannot borrow
    one. The absence of a declaration is refusal (12.f): with nothing declared, only the
    operator may reorder. An anchor nobody owns (`owner_uid` None) admits nobody.
    """

    def __init__(self, declared: Iterable[str] = (), *, owner_uid: int | None, anchor: str) -> None:
        self._declared = tuple(declared)
        self._owner_uid = owner_uid
        self._anchor = anchor

    @property
    def declared(self) -> frozenset[str]:
        return frozenset(self._declared)

    @property
    def anchor(self) -> str:
        return self._anchor

    def decide(self, source: str | None, caller: Caller) -> PriorityDecision:
        owner = self._owner_uid is not None and caller.uid == self._owner_uid
        if source is None:
            if owner:
                return PriorityDecision(admitted=True, principal=f"operator:{caller.name}")
            return PriorityDecision(
                admitted=False,
                principal=f"account:{caller.name}",
                reason=(
                    f"the account {caller.name} does not own {self._anchor}, so it is not the "
                    "operator; an automation must name a source declared in "
                    "[queue.priority] sources"
                ),
            )
        principal = f"source:{source}"
        if source not in self._declared:
            declared = ", ".join(self._declared) or "none"
            return PriorityDecision(
                admitted=False,
                principal=principal,
                reason=(
                    f"source {source!r} is not declared in [queue.priority] sources in "
                    f"{self._anchor} (declared: {declared})"
                ),
            )
        if not owner:
            return PriorityDecision(
                admitted=False,
                principal=principal,
                reason=(
                    f"source {source!r} was named by the account {caller.name}, which does "
                    f"not own {self._anchor}; a declared source runs as the operator's account"
                ),
            )
        return PriorityDecision(admitted=True, principal=principal)
