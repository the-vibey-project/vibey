# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

type TomlTable = dict[str, Any]  # Any: what tomllib.loads returns; each reader checks its values


@dataclass(frozen=True)
class PinActionsConfig:
    """`[pin_actions]`: how `vibey-gh pin-actions` keeps the commit pins fresh.

    A pin never moves by itself, and Dependabot cannot be told to skip only the managed
    workflows, so `pin-actions --refresh` is the one path that moves the pins in the
    hand-written files. `hold` names the `owner/repo` actions a refresh must leave on the
    commit they are on (a version known bad, a release under review); a held pin is reported
    and never counted stale. `labels` are applied when the weekly freshness check opens its
    one tracking issue; they must already exist on the forge.
    """

    hold: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        InfrastructureGhConfig._unique_nonempty("pin_actions.hold", self.hold)
        InfrastructureGhConfig._unique_nonempty("pin_actions.labels", self.labels)
        for action in self.hold:
            if not re.fullmatch(r"[A-Za-z0-9][\w.-]*/[\w.-]+", action):
                raise ValueError(f"pin_actions.hold entry {action!r} is not an owner/repo")

    @classmethod
    def from_table(cls, section: TomlTable) -> PinActionsConfig:
        """`[pin_actions]` as TOML hands it over."""
        return cls(
            hold=tuple(section.get("hold", ())),
            labels=tuple(section.get("labels", ())),
        )
