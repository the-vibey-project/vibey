# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.interfaces.engine_dispatch_config_interface import (
    EngineDispatchConfigInterface,
)


@dataclass(frozen=True, slots=True)
class EngineDispatchConfig(EngineDispatchConfigInterface):
    """`[engines]`'s dispatch keys (ADR-0079).

    `mode` is `singleton` (today's selection: the local tier whenever it has weight),
    `hybrid` (local engines fill their declared `slots` first; a paid engine takes a BUILD
    job only once every eligible local slot is occupied, the job has waited
    `overflow_after_seconds`, and fewer than `paid_daily_cap` overflows were recorded for
    the project this UTC day) or `auto` (one of the two, from the recorded measurement;
    `singleton` whenever there is none that is current).

    `paid_daily_cap` is a count and never a switch-off of the cap: there is no value that
    means "uncapped", because a paid declaration without a cap is lawful by one path only
    (sub-doctrine 8.b) and it is not this key. Zero means no paid overflow at all.
    """

    mode: str = Config.DEFAULT_ENGINE_DISPATCH_MODE
    overflow_after_seconds: int = Config.DEFAULT_OVERFLOW_AFTER_SECONDS
    paid_daily_cap: int = Config.DEFAULT_PAID_DAILY_CAP
    slot_poll_seconds: int = Config.DEFAULT_SLOT_POLL_SECONDS
    slots: Mapping[str, int] = field(default_factory=dict)
    auto_window_hours: int = Config.DEFAULT_AUTO_WINDOW_HOURS
    auto_min_sessions: int = Config.DEFAULT_AUTO_MIN_SESSIONS
    auto_min_contention: float = Config.DEFAULT_AUTO_MIN_CONTENTION
    auto_max_age_hours: int = Config.DEFAULT_AUTO_MAX_AGE_HOURS

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "EngineDispatchConfig":
        """Read the dispatch keys of `[engines]` from a whole parsed document or a project's
        stored config. A stored `engines` that is a list -- the Kubernetes resource's
        allow-list -- configures no dispatch, and reads as every default."""
        raw = data.get("engines")
        if raw is None or isinstance(raw, list):
            return cls()
        if not isinstance(raw, Mapping):
            raise ConfigError("engines", "must be a table")
        table = dict(raw)
        mode = Config._optional(
            table, "mode", "engines.mode", str, Config.DEFAULT_ENGINE_DISPATCH_MODE
        )
        if mode not in Config.ENGINE_DISPATCH_MODES:
            raise ConfigError("engines.mode", f"must be one of {Config.ENGINE_DISPATCH_MODES}")
        contention = table.get("auto_min_contention", Config.DEFAULT_AUTO_MIN_CONTENTION)
        if (
            isinstance(contention, bool)
            or not isinstance(contention, int | float)
            or not 0 <= contention <= 1
        ):
            raise ConfigError("engines.auto_min_contention", "must be a number from 0 to 1")
        slots = Config._optional(table, "slots", "engines.slots", dict, {})
        for engine, count in slots.items():
            if engine not in Config.KNOWN_ENGINES:
                raise ConfigError("engines.slots", f"unknown engine {engine!r}")
            if type(count) is not int or count < 1:
                raise ConfigError(f"engines.slots.{engine}", "must be a positive integer")
        return cls(
            mode=mode,
            overflow_after_seconds=cls._whole(
                table, "overflow_after_seconds", Config.DEFAULT_OVERFLOW_AFTER_SECONDS, 0
            ),
            paid_daily_cap=cls._whole(table, "paid_daily_cap", Config.DEFAULT_PAID_DAILY_CAP, 0),
            slot_poll_seconds=cls._whole(
                table, "slot_poll_seconds", Config.DEFAULT_SLOT_POLL_SECONDS, 1
            ),
            slots=dict(slots),
            auto_window_hours=cls._whole(
                table, "auto_window_hours", Config.DEFAULT_AUTO_WINDOW_HOURS, 1
            ),
            auto_min_sessions=cls._whole(
                table, "auto_min_sessions", Config.DEFAULT_AUTO_MIN_SESSIONS, 1
            ),
            auto_min_contention=float(contention),
            auto_max_age_hours=cls._whole(
                table, "auto_max_age_hours", Config.DEFAULT_AUTO_MAX_AGE_HOURS, 1
            ),
        )

    @staticmethod
    def _whole(table: dict[str, Any], key: str, default: int, minimum: int) -> int:
        value = table.get(key, default)
        # bool is an int to isinstance; a count written `true` is a mistake.
        if type(value) is not int or value < minimum:
            raise ConfigError(f"engines.{key}", f"must be an integer of at least {minimum}")
        return value
