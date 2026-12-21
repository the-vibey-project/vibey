# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.effort import Effort


@dataclass(frozen=True, slots=True)
class EffortRun:
    """One engine at one requested effort: the argv it passes, the effort it really
    achieves, the model when anything in vibey names it, and why when nothing does."""

    effort: Effort
    argv: tuple[str, ...]
    achieved: Effort
    model: str | None
    chosen_by: str | None
    notes: str
