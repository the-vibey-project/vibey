# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field

from vibey.domain.engine.models.phase_config import PhaseConfig


@dataclass(frozen=True, slots=True)
class PhasesConfig:
    design: PhaseConfig = field(default_factory=lambda: PhaseConfig(effort="high"))
    build: PhaseConfig = field(default_factory=lambda: PhaseConfig(effort="low"))
    review: PhaseConfig = field(default_factory=lambda: PhaseConfig(effort="high"))
