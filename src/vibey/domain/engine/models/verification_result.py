# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.domain.engine.models.verification_dimension import VerificationDimension


@dataclass(slots=True, frozen=True)
class VerificationResult:
    passed: bool
    dimension_results: Mapping[str, bool]
    failed_dimension: VerificationDimension | None = None
    failure_reason: str | None = None
