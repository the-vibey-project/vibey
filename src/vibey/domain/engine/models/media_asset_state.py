# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class MediaAssetState(StrEnum):
    """Where one asset revision is. ``SELECTED`` pins the provider (so a replay never
    rotates again), and ``SUBMITTING`` is written before the provider is called, so a
    replay after a crash knows a submission may already exist."""

    SELECTED = "selected"
    SUBMITTING = "submitting"
    RUNNING = "running"
    READY = "ready"
    BLOCKED = "blocked"
    FAILED = "failed"
