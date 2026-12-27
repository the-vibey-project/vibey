# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class ReapSource(StrEnum):
    """Where a verdict was measured -- and so who wrote the names in it."""

    JOB_QUEUE = "job_queue"
    """vibey's own PostgreSQL job queue: vibey's rows, vibey's words (`trusted`)."""

    BROKER = "broker"
    """A queue on the broker. Anyone with the broker's credentials names its queues and
    writes its messages' headers, so what a broker verdict names is `untrusted` (SD-01 §4)."""
