# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The graduated gate ladder, declared once and read by the hooks, CI and `vibey-gh`.

`[gates]` in `.vibey-gh.toml` names the levels from smallest to largest, what each level ADDS
and which level each trigger earns. A level is therefore its own additions plus those of every
level below it, so each level holds the one below by construction; the loader refuses a
declaration that would break that (a check added twice, a trigger order that runs a later step
with less than an earlier one), and `tests/meta/test_gate_ladder.py` holds the hooks and
`ci.yml` to it.

A doubt earns the TOP level: an event the declaration does not name, and a pull request whose
base branch is unknown. A check that is skipped on GitHub counts as passed, so a doubt is never
a smaller level (the rule `ci-areas` already follows).
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models.gate_check import GateCheck
from vibey.infrastructure.gh.models.gate_ladder import GateLadder
from vibey.infrastructure.gh.models.gate_level import GateLevel
from vibey.infrastructure.gh.services.ci_areas import CiAreas
from vibey.infrastructure.gh.services.interfaces.gate_ladder_service_interface import (
    GateLadderServiceInterface,
)


class GateLadderService(GateLadderServiceInterface):
    """Implements `GateLadderServiceInterface`."""

    FILE = Path(".vibey-gh.toml")

    # Smallest to largest: a trigger later in the pipeline never runs less than an earlier one.
    ORDERED_TRIGGERS = (
        "pre-commit",
        "pre-push",
        "pull-request-feature",
        "pull-request-integration",
        "pull-request-release",
    )

    _EVENT_TRIGGERS = ("push", "schedule", "workflow_dispatch", "merge_group")

    KEYS = frozenset({"levels", "adds", "triggers", "check", "test_shards", "compatibility_shards"})

    _CHECK_KEYS = frozenset(
        {"local", "ci", "precommit", "hook", "after", "when", "unless", "stands_for", "stream"}
    )

    def __init__(self, ladder: GateLadder) -> None:
        self._ladder = ladder

    @property
    def ladder(self) -> GateLadder:
        return self._ladder

    # ------------------------------------------------------------------ reading

    @classmethod
    def load(cls, path: Path) -> GateLadderService:
        with path.open("rb") as handle:
            return cls.parse(tomllib.load(handle))

    @classmethod
    def parse(cls, declared: Mapping[str, Any]) -> GateLadderService:
        gates = declared.get("gates")
        if not isinstance(gates, dict):
            raise ValueError("no [gates] table declares the gate ladder")
        cls._known(gates, cls.KEYS, "[gates]")
        names = cls._strings(gates, "levels", "[gates]")
        if len(set(names)) != len(names) or not names:
            raise ValueError("[gates] `levels` names no level, or a level twice")
        checks = cls._checks(gates.get("check", {}))
        levels = cls._levels(names, gates.get("adds", {}), checks)
        triggers = cls._triggers(gates.get("triggers", {}), names)
        cls._ordered(levels, checks)
        return cls(
            GateLadder(
                levels=levels,
                checks=checks,
                triggers=triggers,
                test_shards=cls._count(gates, "test_shards"),
                compatibility_shards=cls._count(gates, "compatibility_shards"),
            )
        )

    # ------------------------------------------------------------------ asking

    def check_ids(self, level: str) -> tuple[str, ...]:
        found: list[str] = []
        for declared in self._ladder.levels:
            found.extend(declared.adds)
            if declared.name == level:
                return tuple(found)
        raise ValueError(f"{level!r} is not a declared level")

    def checks(self, level: str) -> tuple[GateCheck, ...]:
        return tuple(self._ladder.checks[name] for name in self.check_ids(level))

    def level_for(self, event: str, base_ref: str, *, integration: str, release: str) -> str:
        top = self._ladder.levels[-1].name
        triggers = self._ladder.triggers
        if event == "pull_request":
            if not base_ref:
                return top
            if base_ref == release:
                return triggers["pull-request-release"]
            if base_ref == integration:
                return triggers["pull-request-integration"]
            return triggers["pull-request-feature"]
        return triggers.get(event, top)

    def applies(self, check: GateCheck, changed: Sequence[str] | None) -> bool:
        """Whether a check has anything to judge in `changed`; an unreadable set means it does."""
        if changed is None or not check.when:
            return True
        wanted = [CiAreas.glob(pattern) for pattern in check.when]
        refused = [CiAreas.glob(pattern) for pattern in check.unless]
        return any(
            any(glob.fullmatch(path) for glob in wanted)
            and not any(glob.fullmatch(path) for glob in refused)
            for path in changed
        )

    # ------------------------------------------------------------------ validation

    @staticmethod
    def _known(table: Mapping[str, Any], keys: frozenset[str], where: str) -> None:
        unknown = sorted(set(table) - keys)
        if unknown:
            raise ValueError(f"{where} has unknown keys {unknown}")

    @staticmethod
    def _strings(table: Mapping[str, Any], key: str, where: str) -> tuple[str, ...]:
        value = table.get(key, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ValueError(f"{where} `{key}` must be a list of strings")
        return tuple(value)

    @staticmethod
    def _count(gates: Mapping[str, Any], key: str) -> int:
        value = gates.get(key, 1)
        if not isinstance(value, int) or value < 1:
            raise ValueError(f"[gates] `{key}` must be a whole number of at least 1")
        return value

    @classmethod
    def _checks(cls, declared: Mapping[str, Any]) -> dict[str, GateCheck]:
        checks: dict[str, GateCheck] = {}
        for name, table in declared.items():
            where = f"[gates.check.{name}]"
            cls._known(table, cls._CHECK_KEYS, where)
            commands = table.get("local", [])
            shaped = isinstance(commands, list) and all(
                isinstance(argv, list) and argv and all(isinstance(a, str) for a in argv)
                for argv in commands
            )
            if not shaped:
                raise ValueError(f"{where} `local` must be a list of commands")
            checks[name] = GateCheck(
                id=name,
                local=tuple(tuple(argv) for argv in commands),
                ci=cls._strings(table, "ci", where),
                precommit=str(table.get("precommit", "")),
                hook=str(table.get("hook", "")),
                after=str(table.get("after", "")),
                when=cls._strings(table, "when", where),
                unless=cls._strings(table, "unless", where),
                stands_for=cls._strings(table, "stands_for", where),
                stream=bool(table.get("stream", False)),
            )
        return checks

    @classmethod
    def _levels(
        cls, names: Sequence[str], adds: Mapping[str, Any], checks: Mapping[str, GateCheck]
    ) -> tuple[GateLevel, ...]:
        for name in adds:
            if name not in names:
                raise ValueError(f"[gates.adds] `{name}` is not a declared level")
        owner: dict[str, str] = {}
        levels: list[GateLevel] = []
        for name in names:
            added = cls._strings(adds, name, "[gates.adds]")
            if not added:
                raise ValueError(f"level `{name}` adds nothing to the level below it")
            for check in added:
                if check in owner:
                    raise ValueError(f"`{check}` is added by both `{owner[check]}` and `{name}`")
                if check not in checks:
                    raise ValueError(f"there is no `[gates.check.{check}]`")
                owner[check] = name
            levels.append(GateLevel(name, added))
        orphans = sorted(set(checks) - set(owner))
        if orphans:
            raise ValueError(f"no level adds the checks {orphans}")
        return tuple(levels)

    @classmethod
    def _triggers(cls, declared: Mapping[str, Any], names: Sequence[str]) -> dict[str, str]:
        missing = sorted({*cls.ORDERED_TRIGGERS, *cls._EVENT_TRIGGERS} - set(declared))
        if missing:
            raise ValueError(f"[gates.triggers] lacks {missing}")
        for trigger, level in declared.items():
            if level not in names:
                raise ValueError(f"[gates.triggers] `{trigger}`: {level!r} is not a declared level")
        for lower, upper in zip(cls.ORDERED_TRIGGERS, cls.ORDERED_TRIGGERS[1:], strict=False):
            if names.index(declared[upper]) < names.index(declared[lower]):
                raise ValueError(f"[gates.triggers] `{upper}` runs a level lower than `{lower}`")
        return {str(k): str(v) for k, v in declared.items()}

    @staticmethod
    def _ordered(levels: Sequence[GateLevel], checks: Mapping[str, GateCheck]) -> None:
        """`after` names a check that the same level or a level below already holds."""
        held: set[str] = set()
        for level in levels:
            held.update(level.adds)
            for name in level.adds:
                after = checks[name].after
                if after and after not in held:
                    raise ValueError(f"`{name}` is after `{after}`, which its level does not hold")
                for stood in checks[name].stands_for:
                    if stood not in held:
                        raise ValueError(
                            f"`{name}` stands for `{stood}`, which its level does not hold"
                        )
