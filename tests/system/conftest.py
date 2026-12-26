# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory app the system tests drive (#432)."""

import pytest

from tests.fakes.app import InMemoryApp, InMemoryResourcesFactory
from vibey.bootstrap.engine.services.system_clock import SystemClock


@pytest.fixture
def memory_app() -> InMemoryApp:
    """Its stores tell the real time: the conductor dates a deferred job from the wall clock,
    so a clock that stood still or ran ahead would hold it back or claim it forever."""
    return InMemoryApp(InMemoryResourcesFactory(SystemClock()))
