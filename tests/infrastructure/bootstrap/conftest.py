# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Loads the bootstrap context's test plugin for this directory (its env guard is set at import).

The guard flag is also raised again before any fixture of a bootstrap test tears down. The
repository's autouse fixtures hold a `monkeypatch` that outlives this directory's own, so a test
that removes the flag (to prove the guard refuses) would otherwise leave the flag absent while
those fixtures call the test-only resets in their teardown.
"""

import os

import pytest

import tests.support.plugins.bootstrap  # noqa: F401


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_teardown(item: pytest.Item) -> None:
    os.environ["AZURE_BOOTSTRAP_ALLOW_RESET"] = "1"
