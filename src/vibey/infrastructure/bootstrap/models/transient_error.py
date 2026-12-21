# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.bootstrap.models.pipeline_error import PipelineError


class TransientError(PipelineError):
    """Marker for known-recoverable failures.

    Not in ``UnrecoverableError``'s tree, so consumers automatically retry.
    """
