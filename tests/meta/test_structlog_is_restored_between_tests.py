# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One test's logging level must not decide whether the next one sees its log events."""

from __future__ import annotations

import logging

import structlog
from structlog.testing import capture_logs

from tests.support.structlog_isolation import restored_structlog


def _quieten() -> None:
    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING))


def _seen() -> list[str]:
    with capture_logs() as logs:
        structlog.get_logger("probe").info("probe_event")
    return [entry["event"] for entry in logs]


def test_a_level_set_inside_the_block_is_gone_after_it() -> None:
    with restored_structlog():
        structlog.reset_defaults()
        with restored_structlog():
            _quieten()
            assert _seen() == []
        # Asked before `_seen`: `capture_logs` itself configures structlog.
        assert not structlog.is_configured()
        assert _seen() == ["probe_event"]


def test_a_configuration_that_was_there_before_is_put_back() -> None:
    with restored_structlog():
        _quieten()
        with restored_structlog():
            structlog.reset_defaults()
            assert _seen() == ["probe_event"]
        assert structlog.is_configured()
        assert _seen() == []
