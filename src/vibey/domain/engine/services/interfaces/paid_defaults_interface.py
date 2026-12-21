# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.paid_surface import PaidSurface
    from vibey.domain.engine.services.interfaces.paid_default_interface import PaidDefaultInterface


@runtime_checkable
class PaidDefaultsInterface(Protocol):
    @property
    def declaration(self) -> str: ...

    @property
    def surfaces(self) -> tuple[PaidSurface, ...]: ...

    def default_for(self, surface: PaidSurface) -> PaidDefaultInterface:
        """The fixed default of one surface."""
        ...

    def is_declaration(self, value: str) -> bool:
        """Whether `value` is the word that declares a paid counterparty without naming it."""
        ...

    def resolve(self, surface: PaidSurface, declared: str) -> str:
        """The surface's default adapter for the bare declaration, else `declared` unchanged."""
        ...
