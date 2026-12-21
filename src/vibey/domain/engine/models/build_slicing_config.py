# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.slicing import Slicing


@dataclass(frozen=True, slots=True)
class BuildSlicingConfig:
    """`[build.slicing]`: how a large BUILD plan is grouped into the CDD layers (ADR-0092).

    `max_children` is the most children one group holds before the plan gains the next layer out
    (stories, then epics, phases, project). Lower slices finer and serialises more; higher
    keeps a plan flatter. At least 2: a group of one groups nothing.
    """

    max_children: int = Slicing.DEFAULT_MAX_CHILDREN

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "BuildSlicingConfig":
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [build.slicing] key")
        value = table.get("max_children", Slicing.DEFAULT_MAX_CHILDREN)
        if isinstance(value, bool) or not isinstance(value, int) or value < 2:
            raise ConfigError(
                f"{path}.max_children", f"must be an integer of at least 2, got {value!r}"
            )
        return cls(max_children=value)
