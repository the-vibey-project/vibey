# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[engines.evidence]`: how far measured evidence may move a rotation weight (#707, 8.g)."""

from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.evidence_band import EvidenceBand


@dataclass(frozen=True, slots=True)
class EvidenceConfig:
    """The declared band, and the most recent measured runs per engine that are read."""

    enabled: bool = True
    floor: float = 0.5
    ceiling: float = 1.5
    min_samples: int = 20
    success_share: float = 0.5
    window: int = 50

    def __post_init__(self) -> None:
        try:
            self.to_band()
        except ValueError as refused:
            # `EvidenceBand` owns its rules, and each of its messages starts with the field.
            name, _, reason = str(refused).partition(" ")
            raise ConfigError(f"engines.evidence.{name}", reason) from None
        if not 1 <= self.window <= 1000:
            raise ConfigError("engines.evidence.window", "must be between 1 and 1000")

    def to_band(self) -> EvidenceBand:
        return EvidenceBand(
            floor=self.floor,
            ceiling=self.ceiling,
            min_samples=self.min_samples,
            success_share=self.success_share,
        )

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "EvidenceConfig":
        """Validate one already-parsed table; `path` names it in any error."""
        defaults = cls()

        def read(key: str, kinds: tuple[type, ...], wanted: str) -> Any:
            value = table.get(key, getattr(defaults, key))
            # A TOML bool is a Python int, so it is refused wherever a number is wanted.
            if not isinstance(value, kinds) or (isinstance(value, bool) and bool not in kinds):
                raise ConfigError(f"{path}.{key}", f"must be {wanted}")
            return value

        return cls(
            enabled=read("enabled", (bool,), "true or false"),
            floor=float(read("floor", (int, float), "a number")),
            ceiling=float(read("ceiling", (int, float), "a number")),
            min_samples=read("min_samples", (int,), "an integer"),
            success_share=float(read("success_share", (int, float), "a number")),
            window=read("window", (int,), "an integer"),
        )
