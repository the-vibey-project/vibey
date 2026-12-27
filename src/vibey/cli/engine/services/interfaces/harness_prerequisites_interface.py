# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the harness's prerequisites. Declares only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.test_harness_settings_interface import (
        TestHarnessSettingsInterface,
    )


@runtime_checkable
class HarnessPrerequisitesInterface(Protocol):
    def check(self, settings: TestHarnessSettingsInterface) -> str | None:
        """None when the local harness can run, or one line saying why it cannot."""
        ...
