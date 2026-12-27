# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.corpus_mode import CorpusMode


@dataclass(frozen=True, slots=True)
class CorpusConfig:
    """`[design.corpus]`: the local corpus DESIGN research reads. Off unless declared.

    `index` is the file `vibey corpus build` wrote; empty means the person's state folder.
    """

    mode: CorpusMode = CorpusMode.OFF
    index: str = ""
    max_passages: int = 5
    budget_chars: int = 8_000

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "CorpusConfig":
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [design.corpus] key")
        mode = table.get("mode", CorpusMode.OFF.value)
        choices = tuple(choice.value for choice in CorpusMode)
        if not isinstance(mode, str) or mode not in choices:
            raise ConfigError(f"{path}.mode", f"must be one of {choices}, got {mode!r}")
        index = table.get("index", "")
        if not isinstance(index, str):
            raise ConfigError(f"{path}.index", "must be a string")
        limits = {"max_passages": (5, 1, 20), "budget_chars": (8_000, 500, 64_000)}
        numbers: dict[str, int] = {}
        for key, (default, low, high) in limits.items():
            value = table.get(key, default)
            if type(value) is not int or not low <= value <= high:
                raise ConfigError(f"{path}.{key}", f"must be an integer from {low} to {high}")
            numbers[key] = value
        return cls(mode=CorpusMode(mode), index=index, **numbers)
