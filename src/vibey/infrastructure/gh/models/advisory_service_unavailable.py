# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class AdvisoryServiceUnavailable(RuntimeError):
    """`npm audit` could not reach the advisory service, so no audit happened.

    Distinct from every other `RuntimeError` the gate raises: `on_unavailable` may turn
    this one into a warning, and only this one.
    """
