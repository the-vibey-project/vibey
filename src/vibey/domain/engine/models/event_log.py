# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.contracts.event_envelope import EventEnvelope


@dataclass(frozen=True, slots=True)
class EventLog:
    """Where a runner writes a run's events, as a template over `{cwd}`, `{state_dir}` and
    `{run_id}`, and how each line is shaped. `None` is unverified."""

    path: str | None = None
    envelope: EventEnvelope | None = None
