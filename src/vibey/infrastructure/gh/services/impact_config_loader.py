# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models.impact_config import ImpactConfig
from vibey.infrastructure.gh.models.impact_map_support import ImpactMapSupport
from vibey.infrastructure.gh.services.interfaces.impact_config_loader_interface import (
    ImpactConfigLoaderInterface,
)


class ImpactConfigLoader(ImpactConfigLoaderInterface):
    """Reads `.github/test-impact.toml`; a missing file is the defaults, a bad one raises."""

    @classmethod
    def load(cls, path: Path) -> ImpactConfig:
        if not path.is_file():
            return ImpactConfig()
        with path.open("rb") as handle:
            declared = tomllib.load(handle)
        return cls.parse(declared)

    @classmethod
    def parse(cls, declared: Mapping[str, Any]) -> ImpactConfig:
        """Refuses an unknown table or key: a typo in `full` would otherwise weaken the policy
        without a word."""
        for name, table in declared.items():
            if name not in ImpactMapSupport._TABLES or not isinstance(table, dict):
                raise ValueError(f"[{name}] is not a table of the test-impact map")
            unknown = sorted(set(table) - ImpactMapSupport._TABLES[name])
            if unknown:
                raise ValueError(f"[{name}] has unknown keys {unknown}")
        base = ImpactConfig()
        pick = cls._reader(declared)
        return ImpactConfig(
            map_path=pick("map", "path", base.map_path, str),
            source_roots=tuple(pick("sources", "roots", list(base.source_roots), list)),
            test_paths=tuple(pick("tests", "paths", list(base.test_paths), list)),
            test_file_globs=tuple(pick("tests", "file_globs", list(base.test_file_globs), list)),
            always_paths=tuple(pick("tests", "always", list(base.always_paths), list)),
            default_base=pick("select", "default_base", base.default_base, str),
            new_source_is_full=pick("select", "new_source_is_full", base.new_source_is_full, bool),
            full_paths=tuple(pick("select", "full", list(base.full_paths), list)),
            inert_paths=tuple(pick("select", "inert", list(base.inert_paths), list)),
            run_args=tuple(pick("run", "args", list(base.run_args), list)),
        )

    @staticmethod
    def _reader(declared: Mapping[str, Any]) -> Any:
        def pick(table: str, key: str, default: Any, kind: type) -> Any:
            value: Any = declared.get(table, {}).get(key, default)
            if kind is list:
                shaped = isinstance(value, list) and all(isinstance(item, str) for item in value)
            else:
                shaped = isinstance(value, kind)
            if not shaped:
                shape = "a list of strings" if kind is list else f"a {kind.__name__}"
                raise ValueError(f"[{table}] `{key}` must be {shape}")
            return value

        return pick
