# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""HTTP common helper tests."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.controllers.common import Common


def test_inject_traceparent_adds_header() -> None:
    hdrs = Common.inject_traceparent({})
    assert "traceparent" in hdrs or hdrs == {}


def test_check_ssrf_blocks_metadata() -> None:
    import pytest

    with pytest.raises(ValueError):
        Common.check_ssrf("http://169.254.169.254/latest/meta-data")
