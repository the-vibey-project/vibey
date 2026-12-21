# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts of `infrastructure/backend.py`: reading ``[profiles.<name>]``
tables, resolving a profile against the process environment, and reading back
which backend a session last ran on."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.services.interfaces.backend_profile_interface import (
        BackendProfileInterface,
    )


@runtime_checkable
class BackendProfileLoaderInterface(Protocol):
    def parse(self, table: object, *, source: str) -> Mapping[str, BackendProfileInterface]:
        """Every profile in one file's ``[profiles]`` table, validated."""
        ...

    def select(
        self, profiles: Mapping[str, BackendProfileInterface], name: str | None
    ) -> BackendProfileInterface:
        """The named profile, or the default Anthropic profile when none is named."""
        ...
