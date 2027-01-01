# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The rules of `vibey config refresh` (pure)."""

import shlex
from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import Final

from vibey.domain.engine.models.config_refresh_refused import ConfigRefreshRefused
from vibey.domain.engine.models.config_table_change import ConfigTableChange
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.declared_runner_rules import DeclaredRunnerRules
from vibey.domain.engine.services.interfaces.config_refresh_interface import (
    ConfigRefreshInterface,
)


class ConfigRefresh(ConfigRefreshInterface):
    TABLES: Final = (
        "gates",
        "build",
        "design",
        "visual",
        "notifications",
        "telemetry",
        "deploy",
        "phases",
    )
    """The tables a refresh may change. Those that widen what a session can reach, spend or
    send off the machine are left to a new project."""

    NARROWED: Final = MappingProxyType({"deploy": ("skip",)})
    """Tables of which a refresh copies only these keys. `skip` can only decline a deployment;
    the rest of `[deploy]` says which cloud one would change."""

    def tables(self, requested: Sequence[str]) -> tuple[str, ...]:
        refused = [name for name in requested if name not in ConfigRefresh.TABLES]
        if refused:
            raise ConfigRefreshRefused(
                f"{', '.join(refused)} cannot be refreshed; choose from "
                f"{', '.join(ConfigRefresh.TABLES)}"
            )
        return tuple(dict.fromkeys(requested)) or ("gates",)

    def changes(
        self,
        stored: Mapping[str, object],
        declared: Mapping[str, object],
        tables: Sequence[str],
    ) -> tuple[ConfigTableChange, ...]:
        found: list[ConfigTableChange] = []
        for table in tables:
            old, new = stored.get(table), declared.get(table)
            before = old if isinstance(old, Mapping) else {}
            after = new if isinstance(new, Mapping) else {}
            if only := ConfigRefresh.NARROWED.get(table):
                after = {key: value for key, value in before.items() if key not in only} | {
                    key: value for key, value in after.items() if key in only
                }
                if after == before:
                    continue
                new = after or None
            elif old == new:
                continue
            keys = tuple(
                sorted(key for key in {*before, *after} if before.get(key) != after.get(key))
            )
            found.append(ConfigTableChange(table, keys, new))
        return tuple(found)

    def held_back(
        self, stored: Mapping[str, object], declared: Mapping[str, object]
    ) -> tuple[str, ...]:
        found: list[str] = []
        for table, only in ConfigRefresh.NARROWED.items():
            old, new = stored.get(table), declared.get(table)
            before = old if isinstance(old, Mapping) else {}
            after = new if isinstance(new, Mapping) else {}
            found.extend(
                f"{table}.{key}"
                for key in sorted({*before, *after} - set(only))
                if before.get(key) != after.get(key)
            )
        return tuple(found)

    def merged(
        self, stored: Mapping[str, object], changes: Sequence[ConfigTableChange]
    ) -> dict[str, object]:
        merged = dict(stored)
        for change in changes:
            if change.value is None:
                merged.pop(change.table, None)
            else:
                merged[change.table] = change.value
        return merged

    def commands(self, item: str, payload: Mapping[str, object]) -> tuple[tuple[str, str], ...]:
        verification = payload.get("verification")
        commands = verification.get("commands") if isinstance(verification, Mapping) else None
        if not isinstance(commands, (list, tuple)):
            return ()
        return tuple((item, str(command)) for command in commands)

    def blockers(
        self,
        *,
        phase: Phase | UnrecognizedPhase,
        cycle: int,
        max_cycles: int,
        stored: Mapping[str, object],
        changes: Sequence[ConfigTableChange],
        planned: Sequence[tuple[str, str]],
        leased: int,
        replan: bool,
        kept: Sequence[tuple[str, str]] = (),
    ) -> tuple[str, ...]:
        found: list[str] = []
        if not isinstance(phase, Phase):
            found.append(f"phase {phase.value!r} is not one this vibey knows")
        if leased:
            found.append(f"{leased} job(s) of this project are running: stop its workers first")
        if replan:
            if phase != Phase.BUILD:
                found.append(f"only a project in BUILD can be planned again, not {phase.value}")
            if cycle + 1 > max_cycles:
                found.append(f"cycle {cycle} is the last one max_cycles {max_cycles} allows")
            if kept and (stale := self._stale(self.merged(stored, changes), kept)):
                found.append(
                    "your own check does not fit the new settings and would be planned again "
                    "unchanged: " + "; ".join(stale)
                )
        elif any(change.table == "gates" for change in changes):
            stale = self._stale(self.merged(stored, changes), planned)
            if stale:
                found.append(
                    "queued work was planned for other settings: "
                    + "; ".join(stale)
                    + ". Add --replan to plan it again"
                )
        return tuple(found)

    @staticmethod
    def _stale(config: Mapping[str, object], planned: Sequence[tuple[str, str]]) -> tuple[str, ...]:
        rules, runner = DeclaredRunnerRules(), DeclaredRunner.from_config(config)
        found: list[str] = []
        for item, command in planned:
            try:
                words = shlex.split(command)
            except ValueError:
                continue
            if problem := rules.problem(runner, words):
                found.append(f"item {item!r} verification {command!r} {problem}")
        return tuple(dict.fromkeys(found))
