# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AutonomyConfig:
    """The operator's standing grant, declared in `[autonomy]` (ratified by the operator's
    merge of #1300, 2026-10-01).

    vibey-gh does not act on it: agents read it, through the pointer in CLAUDE.md, AGENTS.md
    and GEMINI.md, as the operator's instruction. It is declared here so that it is
    validated rather than merely tolerated -- `doctor` used to report the whole table as one
    "vibey-gh does not read" -- and so that a grant is never read without its bounds: a
    `standing_grant` with an empty `never` is refused, because a grant is read narrowly
    (12.d) and one that names no edge has none to read. The `never` list restates where the
    SD-01 floor meets the work; it does not move the floor.
    """

    standing_grant: bool = False
    operator_role: str = ""
    scope: tuple[str, ...] = ()
    never: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        if not isinstance(self.standing_grant, bool):
            raise TypeError("autonomy.standing_grant must be true or false")
        if not isinstance(self.operator_role, str):
            raise TypeError("autonomy.operator_role must be a string")
        InfrastructureGhConfig._unique_nonempty("autonomy.scope", self.scope)
        InfrastructureGhConfig._unique_nonempty("autonomy.never", self.never)
        if self.standing_grant and not self.never:
            raise ValueError(
                "autonomy.never must name the grant's bounds when standing_grant is true"
            )
