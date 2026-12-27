# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Re-exports the gh context's fixtures (tests/support/plugins/gh.py) for this directory."""

import pytest

from tests.support.plugins.gh import (  # noqa: F401
    _measurements_stay_in_tmp,
    _no_ambient_actions_env,
    _weekday_independent,
    fake_gh,
    pytest_collection_modifyitems,
    scripted_gh,
)


@pytest.fixture(autouse=True)
def _no_broker(monkeypatch: pytest.MonkeyPatch) -> None:
    """No review or triage here goes to the operator's own loop service (vibey#612)."""
    monkeypatch.delenv("VIBEY_BUS_AMQP_URL", raising=False)
