# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.run_web_access import RunWebAccess


@runtime_checkable
class RunWebGrantsInterface(Protocol):
    """Opens and closes one engine run's web access."""

    def open(self, run_id: UUID, folder: Path | None) -> RunWebAccess:
        """The run's web access. With no `folder` (the run has no owner-only folder of its own)
        it is none, `NO_RUN_FOLDER`, and the hub is not asked; with no running hub it is none,
        `NO_HUB`, and nothing is written; otherwise a grant is minted into `folder` with the
        wall clock's now and the access is `hub`. A grant that cannot be minted is logged by
        principal and error class, never by token, and the access is none, `NO_TOKEN`. Never
        raises for any of these."""
        ...

    def close(self, access: RunWebAccess) -> None:
        """Revokes the access's grant, if it has one; idempotent. A revocation that fails is
        logged (never with a token) and swallowed, so it never takes the place of the run's own
        outcome."""
        ...
