# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The composition root's part of `ledger.rotate` (vibey#114)."""

from datetime import timedelta

from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport


def test_a_rotation_job_holds_a_fifteen_minute_lease() -> None:
    assert BootstrapSupport.lease_for_kind("ledger.rotate") == timedelta(minutes=15)
