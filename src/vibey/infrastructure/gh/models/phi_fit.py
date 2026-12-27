# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class PhiFit:
    """What fitting the duration dilation φ found, and the basis of it (ADR gh/0005, #1561).

    `fitted` is the one switch a repair ranking reads. `n` is the graded runs used and
    `required_n` the number required, both recorded whether or not the fit is trusted.
    `exponents` holds one `(material, k_m)` per material that earned one; `error` and
    `error_unfitted` are the leave-one-out mean squared errors of the fit and of φ ≡ 1.
    """

    n: int
    required_n: int
    fitted: bool
    reason: str
    version: str
    floor: float
    epsilon: float
    ridge: float
    min_varied: int
    digest: str | None = None
    intercept: float | None = None
    pooled: float | None = None
    exponents: tuple[tuple[str, float], ...] = ()
    error: float | None = None
    error_unfitted: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "exponents": dict(self.exponents)}
