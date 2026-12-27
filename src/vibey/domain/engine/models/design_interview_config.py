# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.default_scope import DefaultScope
from vibey.domain.engine.services.design_default_scope import DesignDefaultScope


@dataclass(frozen=True, slots=True)
class DesignInterviewConfig:
    """`[design.interview]`: how the DESIGN interview declares its defaults.

    `default_scope` decides whose appetite a question's default follows: `narrowest`
    (the default) rewrites a yes/no question that proposes an artefact the intake does
    not name from an affirmative default to "No", keeping the model's own default in
    the ledger beside it; `model` records the model's default unchanged.
    """

    default_scope: DefaultScope = DesignDefaultScope.DEFAULT_SCOPE

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "DesignInterviewConfig":
        from vibey.domain.engine.services.config import Config

        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [design.interview] key")
        raw = Config._optional(
            table, "default_scope", path, str, DesignDefaultScope.DEFAULT_SCOPE.value
        )
        try:
            return cls(default_scope=DefaultScope(raw))
        except ValueError as exc:
            allowed = ", ".join(scope.value for scope in DefaultScope)
            raise ConfigError(
                f"{path}.default_scope", f"must be one of {allowed}, got {raw!r}"
            ) from exc
