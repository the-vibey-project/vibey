# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.forge_kind import ForgeKind
from vibey.infrastructure.gh.services.interfaces.not_supported_interface import (
    NotSupportedInterface,
)


@dataclass(frozen=True)
class NotSupported(NotSupportedInterface):
    """A verb this forge has no equivalent for, and why (vibey-gh ADR 0001)."""

    kind: ForgeKind
    verb: str
    reason: str

    @property
    def problem(self) -> str:
        return f"{self.kind.value} does not support {self.verb}: {self.reason}"

    @staticmethod
    def is_problem(problem: str) -> bool:
        """Whether an adapter's `problem` sentence is a `NotSupported` one, and so says the forge
        has no such object, rather than that it could not be asked."""
        return any(problem.startswith(f"{kind.value} does not support ") for kind in ForgeKind)
