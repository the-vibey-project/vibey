# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.forbidden_environment_interface import (
        ForbiddenEnvironmentInterface,
    )


@runtime_checkable
class EnvironmentAllowListInterface(Protocol):
    """The names and prefixes a child may receive, under a rule nothing can widen."""

    @property
    def names(self) -> frozenset[str]:
        """Exact names admitted."""
        ...

    @property
    def prefixes(self) -> tuple[str, ...]:
        """Prefixes admitted (declared with a trailing `*`)."""
        ...

    @property
    def forbidden(self) -> ForbiddenEnvironmentInterface:
        """The rule every entry, and every admitted name, is checked against."""
        ...

    def entries(self) -> tuple[str, ...]:
        """Every entry as it would be declared: names, then prefixes with their `*`."""
        ...

    def admits(self, name: str) -> bool:
        """Whether `name` may reach the child: declared, and not forbidden."""
        ...

    def extended(
        self,
        entries: Iterable[str],
        *,
        forbidden: ForbiddenEnvironmentInterface | None = ...,
        where: str = ...,
    ) -> EnvironmentAllowListInterface:
        """This list plus `entries`, all re-checked under `forbidden`; raises
        ValueError on an entry the rule refuses."""
        ...
