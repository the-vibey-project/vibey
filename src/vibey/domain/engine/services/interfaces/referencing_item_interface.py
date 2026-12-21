# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.verification_commands_interface import (
        VerificationCommandsInterface,
    )


@runtime_checkable
class ReferencingItemInterface(Protocol):
    """What the checker reads of a work item: who it is, what it waits for, what it
    says it will create, and the commands that verify it."""

    @property
    def item_id(self) -> str: ...

    @property
    def depends_on(self) -> tuple[str, ...]: ...

    @property
    def files_touched_hint(self) -> tuple[str, ...]: ...

    @property
    def acceptance_ids(self) -> tuple[str, ...]: ...

    @property
    def verification(self) -> VerificationCommandsInterface: ...
