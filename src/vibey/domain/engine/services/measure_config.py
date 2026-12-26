# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.measurement_scope import MeasurementScope
from vibey.domain.engine.services.interfaces.measure_config_interface import MeasureConfigInterface


@dataclass(frozen=True, slots=True)
class MeasureConfig(MeasureConfigInterface):
    """`[measure]`: where measurements go and how often samplers run (8.g).

    `logs` paths are kept as written; whoever reads them resolves them.
    """

    fleet_project_id: UUID = MeasurementScope.FLEET_PROJECT_ID
    sample_seconds: int = 60
    family_telemetry: bool = True
    family_spans: bool = False
    logs: tuple[str, ...] = (".vibey/measurements.jsonl",)
    amqp_queues: tuple[str, ...] = ()

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "MeasureConfig":
        """Read `[measure]` from a whole parsed document."""
        from vibey.domain.engine.services.config import Config

        table = Config._optional(dict(data), "measure", "measure", dict, {})
        raw_id = Config._optional(
            table,
            "fleet_project_id",
            "measure.fleet_project_id",
            str,
            str(MeasurementScope.FLEET_PROJECT_ID),
        )
        try:
            fleet_project_id = UUID(raw_id)
        except ValueError:
            raise ConfigError(
                "measure.fleet_project_id", f"must be a UUID, got {raw_id!r}"
            ) from None
        seconds = table.get("sample_seconds", 60)
        if isinstance(seconds, bool) or not isinstance(seconds, int) or seconds < 1:
            raise ConfigError(
                "measure.sample_seconds", "must be a whole number of seconds, at least 1"
            )
        return cls(
            fleet_project_id=fleet_project_id,
            sample_seconds=seconds,
            family_telemetry=Config._optional(
                table, "family_telemetry", "measure.family_telemetry", bool, True
            ),
            family_spans=Config._optional(
                table, "family_spans", "measure.family_spans", bool, False
            ),
            logs=cls._names(table, "logs", (".vibey/measurements.jsonl",)),
            amqp_queues=cls._names(table, "amqp_queues", ()),
        )

    @staticmethod
    def _names(table: dict[str, Any], key: str, default: tuple[str, ...]) -> tuple[str, ...]:
        """A list of names, or the comma-separated text an environment variable gives."""
        if key not in table:
            return default
        value = table[key]
        entries = value.split(",") if isinstance(value, str) else value
        if not isinstance(entries, list) or not all(
            isinstance(entry, str) and entry.strip() for entry in entries
        ):
            raise ConfigError(f"measure.{key}", "must be a list of non-empty strings")
        return tuple(entry.strip() for entry in entries)
