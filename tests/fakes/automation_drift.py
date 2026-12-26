# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An automation-drift check that answers from a script (#801)."""

from vibey.infrastructure.gh.models.gh_config import GhConfig


class ScriptedAutomationDrift:
    """Implements `ManagedAutomationDriftInterface`: the scripted problems, or the scripted
    error, recording each configuration it was asked about."""

    def __init__(self, *problems: str, error: Exception | None = None) -> None:
        self._problems = problems
        self._error = error
        self.calls: list[GhConfig] = []

    def problems(self, cfg: GhConfig) -> tuple[str, ...]:
        self.calls.append(cfg)
        if self._error is not None:
            raise self._error
        return self._problems
