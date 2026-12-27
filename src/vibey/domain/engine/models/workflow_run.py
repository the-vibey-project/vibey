# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True)
class WorkflowRun:
    """One run of the remote-command workflow, as the forge shows it."""

    run_id: int
    status: str
    """The forge's word: `queued`, `in_progress`, `completed`, and the like."""
    conclusion: str | None
    url: str
