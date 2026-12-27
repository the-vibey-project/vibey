# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.defect import Defect


@dataclass(frozen=True, slots=True)
class QueueDefectConfig:
    """`[queue.defect]`: when an exhausted job is a defect rather than bad luck.

    When a job's last `identical_failures` failures share one signature (domain/defect.py),
    the worker raises a `defect` gate that offers no more attempts, instead of a grant.
    0 switches the check off; 1 would call every single failure a defect, so it is refused.
    """

    identical_failures: int = Defect.DEFAULT_IDENTICAL_FAILURES

    def __post_init__(self) -> None:
        if self.identical_failures != 0 and self.identical_failures < Defect.MIN_IDENTICAL_FAILURES:
            raise ConfigError(
                "queue.defect.identical_failures",
                f"must be 0 (off) or at least {Defect.MIN_IDENTICAL_FAILURES}",
            )

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "QueueDefectConfig":
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [queue.defect] key")
        value = table.get("identical_failures", Defect.DEFAULT_IDENTICAL_FAILURES)
        # bool is an int to isinstance; a count written `true` is a mistake.
        if type(value) is not int:
            raise ConfigError(
                f"{path}.identical_failures", f"must be a int, got {type(value).__name__}"
            )
        return cls(identical_failures=value)
