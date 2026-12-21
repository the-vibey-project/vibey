# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    pass


@runtime_checkable
class DeploymentConsentStoreInterface(Protocol):
    """Persists the acceptance gate's consent. Consent is digest-bound to
    one spec: a spec change after a loop-back produces a new digest, so a
    stale consent can never be silently reused."""

    async def save_consent(self, project_id: UUID, consent: Any) -> None: ...
