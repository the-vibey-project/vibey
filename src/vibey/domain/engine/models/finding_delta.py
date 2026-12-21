# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.severity import Severity


@dataclass(frozen=True, slots=True)
class FindingDelta:
    finding_id: str
    severity: Severity
    ambiguity: Ambiguity
    text: str
    seq: int
    resolved: bool = False
