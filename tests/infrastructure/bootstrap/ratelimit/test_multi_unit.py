# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Multi-unit rate limiter tests."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.services.multi_unit_limiter import MultiUnitLimiter


def test_multi_unit_limiter_allows_within_budget() -> None:
    lim = MultiUnitLimiter(limits={"pages": (10.0, 1.0)}, fail_closed=False)
    assert lim.allow("pages", 1.0) is True
