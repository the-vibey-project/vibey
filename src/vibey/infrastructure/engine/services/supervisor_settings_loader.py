# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import tomllib
from collections.abc import Mapping
from pathlib import Path

from vibey.domain.engine.models.supervisor_settings import SupervisorSettings
from vibey.infrastructure.engine.models.supervisor_support import SupervisorSupport
from vibey.infrastructure.engine.services.interfaces.supervisor_settings_loader_interface import (
    SupervisorSettingsLoaderInterface,
)


class SupervisorSettingsLoader(SupervisorSettingsLoaderInterface):
    """Declared by `interfaces/supervisor_interface.py`.

    Every key is optional and each one's default is `SupervisorSettings`'s. An unknown
    key or a value of the wrong type is refused by name rather than ignored, so a typo
    never silently reverts a setting to its default."""

    def load(self, path: Path) -> SupervisorSettings:
        if not path.exists():
            return SupervisorSettings()
        with path.open("rb") as handle:
            section = tomllib.load(handle).get("supervisor", {})
        if not isinstance(section, Mapping):
            raise ValueError("[supervisor] must be a table")
        return self.from_mapping(section)

    def from_mapping(self, section: Mapping[str, object]) -> SupervisorSettings:
        unknown = sorted(set(section) - SupervisorSupport._KNOWN)
        if unknown:
            raise ValueError(f"[supervisor] has unknown keys: {', '.join(unknown)}")
        kwargs: dict[str, object] = {}
        for key in SupervisorSupport._STRINGS:
            if key in section:
                kwargs[key] = self._typed(section, key, str)
        for key in SupervisorSupport._INTEGERS:
            if key in section:
                kwargs[key] = self._typed(section, key, int)
        for key in SupervisorSupport._BOOLEANS:
            if key in section:
                kwargs[key] = self._typed(section, key, bool)
        for key in SupervisorSupport._ARGV:
            if key in section:
                value = section[key]
                if not isinstance(value, list) or not all(isinstance(p, str) for p in value):
                    raise ValueError(f"[supervisor] {key} must be a list of strings")
                kwargs[key] = tuple(value)
        return SupervisorSettings(**kwargs)  # type: ignore[arg-type]

    @staticmethod
    def _typed(section: Mapping[str, object], key: str, kind: type) -> object:
        value = section[key]
        # bool is an int subclass; an integer key never accepts true/false.
        if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
            raise ValueError(f"[supervisor] {key} must be a {kind.__name__}")
        return value
