# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contracts for the paid-defaults catalogue.

Mirrors `vibey/domain/paid_defaults.py` (ADR-0016). Interfaces declare; they never
consume. The domain types the seams are declared over are imported under TYPE_CHECKING
only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.paid_defaults import PaidSurface


@runtime_checkable
class PaidDefaultInterface(Protocol):
    @property
    def surface(self) -> PaidSurface: ...

    @property
    def product(self) -> str: ...

    @property
    def adapter(self) -> str: ...

    @property
    def role(self) -> str: ...

    def explain(self, declared: str) -> str:
        """The default and the rule that chose it, for a message to the operator."""
        ...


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
