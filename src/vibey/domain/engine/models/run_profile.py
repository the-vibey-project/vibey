# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class RunProfile:
    """One `[loop_services.profiles.<name>]` table: the protections a loop service applies to a
    run that names it (ADR-0139). Declared in the service's own configuration only."""

    name: str
    isolation: Mapping[str, object] = field(default_factory=dict)
    engine_environment: Mapping[str, object] = field(default_factory=dict)
