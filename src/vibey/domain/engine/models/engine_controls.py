# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EngineControls:
    """A runner's own verbs for a run in flight, as the argv after its binary. `{run_id}`,
    `{cwd}` and, for `prompt`, `{text}` are filled in by the caller. `None` is unverified:
    the runner's CLI definition in this tree does not show that verb."""

    stop: tuple[str, ...] | None = None
    wind_down: tuple[str, ...] | None = None
    prompt: tuple[str, ...] | None = None
