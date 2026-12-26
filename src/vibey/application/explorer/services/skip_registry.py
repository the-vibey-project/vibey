# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A project that declines machine contributions is skipped once and recorded forever (#842).

The policy is the project's to set. Once it has said no, that is not asked again, not even
when a later reading of the policy would answer differently: reopening is a person's act on
the registry file.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.application.explorer.services.interfaces.skip_registry_interface import (
    SkipRegistryInterface,
)
from vibey.domain.explorer.models.policy_verdict import PolicyVerdict
from vibey.domain.explorer.models.skip_record import SkipRecord

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
    from vibey.application.explorer.services.interfaces.skip_store_interface import (
        SkipStoreInterface,
    )
    from vibey.domain.explorer.models.candidate import Candidate


class SkipRegistry(SkipRegistryInterface):
    REASON = "the project's contribution policy declines machine-authored contributions"

    def __init__(self, store: SkipStoreInterface, *, clock: ClockInterface) -> None:
        self._store = store
        self._clock = clock

    def is_skipped(self, repository: str) -> bool:
        return self._store.get(repository) is not None

    def apply(self, candidate: Candidate, verdict: PolicyVerdict) -> bool:
        if self.is_skipped(candidate.repository):
            return False
        if verdict is not PolicyVerdict.DECLINES:
            return True
        self._store.append(
            SkipRecord(candidate.repository, self.REASON, self._clock.now(), candidate.source_url)
        )
        return False
