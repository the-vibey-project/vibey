# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.bootstrap.models.pipeline_error import PipelineError


class UnrecoverableError(PipelineError):
    """Marker: this failure will never succeed on retry.

    Consumers MUST dead-letter messages whose handlers raised any subclass
    of ``UnrecoverableError``. Anything else is transient (abandon → broker
    redelivers).
    """
