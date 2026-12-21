# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Named contracts for concrete infrastructure adapters.

The application ports describe the cross-layer surface.  These narrower
contracts also preserve adapter-specific construction and helper capabilities
without making application code depend on a concrete implementation.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.configurable_automated_review_runner_interface import (
    ConfigurableAutomatedReviewRunnerInterface,
)


@runtime_checkable
class SubprocessAutomatedReviewRunnerInterface(
    ConfigurableAutomatedReviewRunnerInterface, Protocol
): ...
