# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The shared in-memory fakes. `registry.py` says which stands in for which port."""

from tests.fakes.engines import FakeEngineHealthRepository, FakeRotationCursorRepository
from tests.fakes.queue import FakeHumanGateRepository, FakeJobRepository

__all__ = [
    "FakeEngineHealthRepository",
    "FakeHumanGateRepository",
    "FakeJobRepository",
    "FakeRotationCursorRepository",
]
