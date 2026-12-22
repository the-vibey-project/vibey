# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What the manager says when it takes over from bootstrap logging.

These lines run only when bootstrap logging is already configured, which is process state: left
to other tests, whether they were covered depended on how xdist split the suite.
"""

import logging
from collections.abc import Iterator

import pytest

from vibey.infrastructure.bootstrap.services.bootstrap_logger import BootstrapLogger
from vibey.infrastructure.bootstrap.services.telemetry_manager import TelemetryManager


@pytest.fixture
def bootstrapped() -> Iterator[None]:
    """Bootstrap logging on, and the process's logging put back afterwards."""
    root = logging.getLogger()
    was_configured = BootstrapLogger._configured
    level, formatters = root.level, [(h, h.formatter) for h in root.handlers]
    BootstrapLogger._configured = True
    try:
        yield
    finally:
        BootstrapLogger._configured = was_configured
        root.setLevel(level)
        for handler, formatter in formatters:
            handler.setFormatter(formatter)


@pytest.mark.parametrize(
    ("tracer", "said"),
    [
        (None, "Successfully transitioned to structured logging (App Insights not available)"),
        (object(), "Successfully transitioned to full telemetry logging with App Insights"),
    ],
)
def test_the_transition_from_bootstrap_logging_is_reported(
    bootstrapped: None, caplog: pytest.LogCaptureFixture, tracer: object, said: str
) -> None:
    manager = TelemetryManager()
    manager.tracer = tracer

    with caplog.at_level(logging.INFO):
        manager._configure_logging()

    assert said in caplog.messages
