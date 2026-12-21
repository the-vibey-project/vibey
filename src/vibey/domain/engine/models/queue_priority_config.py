# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.queue_priority import QueuePriority


@dataclass(frozen=True, slots=True)
class QueuePriorityConfig:
    """`[queue.priority]`: who besides the operator may move a job ahead (ADR-0054).

    ``sources`` names the automations the operator admits, each exactly as it will
    identify itself. Empty -- the default -- admits nobody but the operator: the
    absence of a grant is refusal (12.f, 12.j), and a source that relays another
    person's words (a label anyone may set, an issue comment) is a stranger however
    it is named. ``operator`` is reserved and never declared.
    """

    sources: tuple[str, ...] = ()

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "QueuePriorityConfig":
        """Validate one already-parsed table; `path` names it in any error."""
        from vibey.domain.engine.services.config import Config

        raw = Config._optional(table, "sources", f"{path}.sources", list, [])
        sources: list[str] = []
        for index, value in enumerate(raw):
            where = f"{path}.sources[{index}]"
            if not isinstance(value, str):
                raise ConfigError(where, "must be a string naming a declared source")
            name = value.strip()
            if not name:
                raise ConfigError(where, "must name a source, not be blank")
            if name == QueuePriority.OPERATOR_SOURCE:
                raise ConfigError(
                    where,
                    f"{QueuePriority.OPERATOR_SOURCE!r} is reserved: the operator is always admitted "
                    "and is never declared",
                )
            if name in sources:
                raise ConfigError(where, f"{name!r} is declared twice")
            sources.append(name)
        return cls(sources=tuple(sources))
