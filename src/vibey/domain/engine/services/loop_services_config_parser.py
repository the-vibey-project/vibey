# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import Any, ClassVar

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_profile import RunProfile
from vibey.domain.engine.models.seat_config import SeatConfig
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.interfaces.loop_services_config_parser_interface import (
    LoopServicesConfigParserInterface,
)
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.domain.engine.services.loop_services_config import LoopServicesConfig
from vibey.domain.engine.services.seat_slug import SeatSlug
from vibey.domain.engine.services.sovereign_model import SovereignModel


class LoopServicesConfigParser(LoopServicesConfigParserInterface):
    """Validates `[loop_services]`; every error names its dotted key (sub-doctrines 8.c, 12.c).

    Exactly two loops, one instance per model: sovereignloop's seats are models, paidloop's
    are engine ids. Throughput is `capacity`, never a copy, so `replicas` is refused.
    """

    REPLICAS_REFUSED: ClassVar[str] = (
        "replicas is not a key: sub-doctrine 8.c runs a single instance per model; "
        "raise capacity instead"
    )
    TWO_LOOPS: ClassVar[str] = (
        "loop_services has exactly two loops (8.c): sovereignloop and paidloop"
    )
    PAID_ENGINES: ClassVar[frozenset[EngineId]] = frozenset(
        {EngineId.CLAUDELOOP, EngineId.CODEXLOOP}
    )
    INTEGER_KEYS: ClassVar[Mapping[str, tuple[int, int | None]]] = MappingProxyType(
        {
            "capacity": (1, 64),
            "router_prefetch": (1, 1000),
            "delivery_limit": (1, 1000),
            "consumer_timeout_seconds": (60, None),
            "residency_min_hold_runs": (0, None),
            "route_wait_seconds": (1, None),
            "run_queue_wait_seconds": (1, None),
            "run_deadline_seconds": (1, None),
            "supersede_grace_seconds": (1, None),
            "stale_lock_seconds": (0, None),
            "probe_timeout_seconds": (1, None),
            "doctor_probe_timeout_seconds": (1, None),
        }
    )
    #: key -> (lowest, whether the lowest value itself is allowed)
    NUMBER_KEYS: ClassVar[Mapping[str, tuple[float, bool]]] = MappingProxyType(
        {"residency_max_wait_seconds": (0.0, True), "schedule_interval_seconds": (0.0, False)}
    )
    BOOLEAN_KEYS: ClassVar[tuple[str, ...]] = ("publish_progress", "unload_on_switch")
    LOOP_KEYS: ClassVar[frozenset[str]] = frozenset(
        {"models", "default_model", "model_context", "seats"}
        | set(INTEGER_KEYS)
        | set(NUMBER_KEYS)
        | set(BOOLEAN_KEYS)
    )

    def parse(self, data: Mapping[str, Any]) -> LoopServicesConfig:
        raw = data.get("loop_services", {})
        if not isinstance(raw, Mapping):
            raise ConfigError("loop_services", "must be a table")
        self._refuse_replicas(raw, "loop_services")
        if set(raw) - {"root", "state_dir", "profiles", *Loop}:
            raise ConfigError("loop_services", self.TWO_LOOPS)
        return LoopServicesConfig(
            root=self._path(raw, "root", "/", allow_empty=False),
            state_dir=self._path(raw, "state_dir", "", allow_empty=True),
            sovereignloop=self._loop(raw.get("sovereignloop", {}), Loop.SOVEREIGNLOOP),
            paidloop=self._loop(raw.get("paidloop", {}), Loop.PAIDLOOP),
            profiles=self._profiles(raw.get("profiles", {})),
        )

    def _profiles(self, raw: object) -> dict[str, RunProfile]:
        """`[loop_services.profiles.<name>]` (ADR-0139). What each table holds is validated by
        the readers of a project's own records, when the service is composed."""
        where = "loop_services.profiles"
        if not isinstance(raw, Mapping):
            raise ConfigError(where, "must be a table of profile tables")
        profiles: dict[str, RunProfile] = {}
        for name, table in raw.items():
            path = f"{where}.{name}"
            if not isinstance(table, Mapping):
                raise ConfigError(path, "must be a table")
            for key, value in table.items():
                if key not in ("isolation", "engine_environment"):
                    raise ConfigError(f"{path}.{key}", f"unknown key {key!r}")
                if not isinstance(value, Mapping):
                    raise ConfigError(f"{path}.{key}", "must be a table")
            profiles[name] = RunProfile(
                name=name,
                isolation=dict(table.get("isolation", {})),
                engine_environment=dict(table.get("engine_environment", {})),
            )
        return profiles

    def _refuse_replicas(self, table: Mapping[str, Any], path: str) -> None:
        if "replicas" in table:
            raise ConfigError(f"{path}.replicas", self.REPLICAS_REFUSED)

    def _path(self, table: Mapping[str, Any], key: str, default: str, *, allow_empty: bool) -> str:
        where = f"loop_services.{key}"
        value = table.get(key, default)
        if not isinstance(value, str):
            raise ConfigError(where, "must be a string")
        if value.startswith("/") or (allow_empty and not value):
            return value
        expected = "empty or an absolute path" if allow_empty else "an absolute path"
        raise ConfigError(where, f"must be {expected}")

    def _loop(self, raw: object, loop: Loop) -> LoopConfig:
        path = f"loop_services.{loop}"
        if not isinstance(raw, Mapping):
            raise ConfigError(path, "must be a table")
        self._refuse_replicas(raw, path)
        for key in raw:
            if key not in self.LOOP_KEYS:
                raise ConfigError(f"{path}.{key}", f"unknown key {key!r}")
        sovereign = loop is Loop.SOVEREIGNLOOP
        if not sovereign and "default_model" in raw:
            raise ConfigError(
                f"{path}.default_model",
                "paidloop's default adapter is claudeloop (sub-doctrine 8.b); "
                "name its seats with models",
            )
        if not sovereign and "model_context" in raw:
            raise ConfigError(
                f"{path}.model_context", "model_context is sovereignloop's: its seats are models"
            )
        models = self._models(raw, path, sovereign)
        default_model = self._default_model(raw, path, models) if sovereign else None
        seats = LoopConfig(models=models, default_model=default_model).effective_models(loop)
        values: dict[str, Any] = {}
        for key, (low, high) in self.INTEGER_KEYS.items():
            if key in raw:
                values[key] = self._integer(raw[key], f"{path}.{key}", low, high)
        for key, (lowest, inclusive) in self.NUMBER_KEYS.items():
            if key in raw:
                values[key] = self._number(raw[key], f"{path}.{key}", lowest, inclusive)
        for key in self.BOOLEAN_KEYS:
            if key in raw:
                values[key] = self._boolean(raw[key], f"{path}.{key}")
        return LoopConfig(
            models=models,
            default_model=default_model,
            model_context=self._model_context(raw, path, seats),
            seats=self._seats(raw, path, seats, loop),
            **values,
        )

    def _models(self, raw: Mapping[str, Any], path: str, sovereign: bool) -> tuple[str, ...]:
        where = f"{path}.models"
        value = raw.get("models", [])
        if not isinstance(value, list) or not all(isinstance(m, str) and m.strip() for m in value):
            raise ConfigError(where, "must be a list of non-empty strings")
        if not sovereign:
            for name in value:
                self._paid_engine(name, where)
        self._slugs(value, where)
        return tuple(value)

    def _paid_engine(self, name: str, where: str) -> None:
        engine = Engine.engine_id_parser().known(name)
        if engine is None or engine.value != name:
            raise ConfigError(where, f"{name} is not an engine id")
        if engine not in self.PAID_ENGINES:
            raise ConfigError(
                where, f"{name} is a sovereignloop engine, not a paid one (sub-doctrine 8.b)"
            )

    def _default_model(self, raw: Mapping[str, Any], path: str, models: tuple[str, ...]) -> str:
        where = f"{path}.default_model"
        value = raw.get("default_model", SovereignModel.default_sovereign_tag())
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(where, "must be a model name")
        if models and value not in models:
            raise ConfigError(where, f"{value} is not one of models")
        if not models:
            self._slugs((value,), where)
        return value

    def _slugs(self, names: Sequence[str], where: str) -> None:
        try:
            SeatSlug().unique(names)
        except ValueError as exc:
            raise ConfigError(where, str(exc)) from exc

    def _model_context(
        self, raw: Mapping[str, Any], path: str, declared: tuple[str, ...]
    ) -> dict[str, int]:
        where = f"{path}.model_context"
        value = raw.get("model_context", {})
        if not isinstance(value, Mapping):
            raise ConfigError(where, "must be a table of model = context window")
        contexts: dict[str, int] = {}
        for model, window in value.items():
            if model not in declared:
                raise ConfigError(f"{where}.{model}", f"{model} is not a declared model")
            contexts[model] = self._integer(window, f"{where}.{model}", 1, None)
        return contexts

    def _seats(
        self, raw: Mapping[str, Any], path: str, declared: tuple[str, ...], loop: Loop
    ) -> dict[str, SeatConfig]:
        where = f"{path}.seats"
        value = raw.get("seats", {})
        if not isinstance(value, Mapping):
            raise ConfigError(where, "must be a table of seat tables")
        seats: dict[str, SeatConfig] = {}
        for name, table in value.items():
            seat = f"{where}.{name}"
            if not isinstance(table, Mapping):
                raise ConfigError(seat, "must be a table")
            self._refuse_replicas(table, seat)
            if name not in declared:
                raise ConfigError(seat, f"{name} is not a declared seat of {loop}")
            for key in table:
                if key != "prefetch":
                    raise ConfigError(f"{seat}.{key}", f"unknown key {key!r}")
            prefetch = table.get("prefetch")
            seats[name] = SeatConfig(
                None if prefetch is None else self._integer(prefetch, f"{seat}.prefetch", 1, 64)
            )
        return seats

    def _integer(self, value: object, where: str, low: int, high: int | None) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConfigError(where, "must be an integer")
        if value < low or (high is not None and value > high):
            bound = f"of at least {low}" if high is None else f"from {low} to {high}"
            raise ConfigError(where, f"must be an integer {bound}")
        return value

    def _number(self, value: object, where: str, lowest: float, inclusive: bool) -> float:
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ConfigError(where, "must be a number")
        if value < lowest or (value == lowest and not inclusive):
            bound = "of at least" if inclusive else "greater than"
            raise ConfigError(where, f"must be a number {bound} {lowest:g}")
        return float(value)

    def _boolean(self, value: object, where: str) -> bool:
        if not isinstance(value, bool):
            raise ConfigError(where, "must be true or false")
        return value
