# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The missing-package warning is said once per process.

The early return is otherwise reached only when two tests that configure telemetry share a
worker, so whether it was covered depended on how xdist split the suite.
"""

import logging

import pytest

from vibey.infrastructure.bootstrap.services.telemetry_manager import TelemetryManager


def test_the_missing_package_warning_is_not_repeated(caplog: pytest.LogCaptureFixture) -> None:
    before = TelemetryManager._missing_package_warned
    try:
        TelemetryManager._warn_missing_package_once()
        caplog.clear()
        with caplog.at_level(logging.DEBUG):
            TelemetryManager._warn_missing_package_once()
        assert caplog.records == []
    finally:
        TelemetryManager._missing_package_warned = before
