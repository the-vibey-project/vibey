# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.engine.models.authentication_failed import AuthenticationFailed
from vibey.domain.engine.models.available import Available
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.window_exhausted import WindowExhausted


class EngineCapacity:
    """Inherited from the *loop family, unchanged in spirit and in the one rule
    that matters: a credits balance has no clock."""

    CapacityState = Available | WindowExhausted | CreditsExhausted | AuthenticationFailed
