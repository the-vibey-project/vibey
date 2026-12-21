# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one catalogue of sub-doctrine 8.b's four paid defaults.

8.b: "Where a human declares a paid counterparty without naming which, the default is fixed":
Claude (paidloop's default model, through claudeloop), VS Code (the default IDE for paid
loops), AWS (the default paid cloud) and GitHub (the default paid forge). The four values live
here, once, as declared data (10.e, 12.c).

The catalogue is consulted only after a human has written a paid declaration. A default among
paid options never makes paid a default over sovereign (8.a): nothing sovereign is resolved.

vibey-gh keeps its own copy of the forge value because it cannot import vibey;
`gap-paid-defaults-agree` holds the two equal. Pure: no I/O, no clock.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from vibey.domain.engine.interfaces.paid_defaults_interface import (
    PaidDefaultInterface,
    PaidDefaultsInterface,
)

PAID_DECLARATION: Final = "paid"
"""The one word that declares a paid counterparty without naming it; compared exactly."""


class PaidSurface(StrEnum):
    ENGINE = "engine"
    IDE = "ide"
    CLOUD = "cloud"
    FORGE = "forge"


@dataclass(frozen=True, slots=True)
class PaidDefault:
    surface: PaidSurface
    product: str
    adapter: str
    role: str

    def explain(self, declared: str) -> str:
        return (
            f"{self.adapter} (declared {declared!r}: {self.product} is {self.role}, "
            "sub-doctrine 8.b)"
        )


DEFAULT_PAID_DEFAULTS: Final[tuple[PaidDefault, ...]] = (
    PaidDefault(
        PaidSurface.ENGINE, "Claude", "claudeloop", "paidloop's default model, through claudeloop"
    ),
    PaidDefault(PaidSurface.IDE, "VS Code", "vscode-paid", "the default IDE for paid loops"),
    PaidDefault(PaidSurface.CLOUD, "AWS", "aws", "the default paid cloud"),
    PaidDefault(PaidSurface.FORGE, "GitHub", "github", "the default paid forge"),
)


class PaidDefaults:
    def __init__(
        self,
        defaults: Sequence[PaidDefault] = DEFAULT_PAID_DEFAULTS,
        *,
        declaration: str = PAID_DECLARATION,
    ) -> None:
        by_surface: dict[PaidSurface, PaidDefault] = {}
        for default in defaults:
            if default.surface in by_surface:
                raise ValueError(
                    f"paid defaults must name every surface exactly once: {default.surface.value} twice"
                )
            by_surface[default.surface] = default
        missing = [s.value for s in PaidSurface if s not in by_surface]
        if missing:
            raise ValueError(
                f"paid defaults must name every surface exactly once: missing {', '.join(missing)}"
            )
        self._by_surface = by_surface
        self._declaration = declaration

    @property
    def declaration(self) -> str:
        return self._declaration

    @property
    def surfaces(self) -> tuple[PaidSurface, ...]:
        return tuple(PaidSurface)

    def default_for(self, surface: PaidSurface) -> PaidDefaultInterface:
        return self._by_surface[surface]

    def is_declaration(self, value: str) -> bool:
        return value == self._declaration

    def resolve(self, surface: PaidSurface, declared: str) -> str:
        return self._by_surface[surface].adapter if self.is_declaration(declared) else declared


PAID_DEFAULTS: Final[PaidDefaultsInterface] = PaidDefaults()
"""The shared catalogue. Annotated with the interface so `mypy --strict` checks the class
against its seam."""
