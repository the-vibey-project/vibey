# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The shared interaction rules (#1510): one implementation for every surface that answers people."""

from __future__ import annotations

from collections.abc import Iterable

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.interaction_policy_interface import (
    InteractionPolicyInterface,
)
from vibey.infrastructure.gh.services.issue_automation import IssueAutomation


class InteractionPolicy(InteractionPolicyInterface):
    """The stateless rules. The caller keeps the count of a thread's interactions."""

    def __init__(
        self,
        *,
        ignore_actors: Iterable[str],
        trusted: Iterable[str],
        respond_to_untrusted: bool,
        max_interactions: int,
    ) -> None:
        normalise = InfrastructureGhConfig.normalise_actor
        self._own = frozenset(normalise(name) for name in ignore_actors)
        self._trusted = frozenset(normalise(name) for name in trusted)
        self._respond_to_untrusted = respond_to_untrusted
        self._max_interactions = max_interactions

    @classmethod
    def from_config(cls, cfg: GhConfig) -> InteractionPolicy:
        owner = (cfg.owner,) if cfg.owner else ()
        return cls(
            ignore_actors=cfg.conversation.ignore_actors,
            trusted=(*cfg.trusted_authors, *owner),
            respond_to_untrusted=cfg.conversation.respond_to_untrusted,
            max_interactions=cfg.conversation.max_interactions,
        )

    def is_own(self, author: str) -> bool:
        return InfrastructureGhConfig.normalise_actor(author) in self._own

    def is_trusted(self, author: str) -> bool:
        actor = InfrastructureGhConfig.normalise_actor(author)
        return bool(actor) and actor in self._trusted

    def may_respond(self, author: str) -> bool:
        return self._respond_to_untrusted or self.is_trusted(author)

    def within_budget(self, interactions: int) -> bool:
        return interactions < self._max_interactions

    def as_data(self, text: str, *, limit: int = 300) -> str:
        return IssueAutomation.sanitize(text, limit=limit)
