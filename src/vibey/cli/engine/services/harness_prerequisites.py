# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""What the local test harness needs before it can run at all (sub-doctrine 8.e, ADR-0045,
issue #466). A missing prerequisite is not a broken harness.

Declared by `interfaces/harness_prerequisites_interface.py`."""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.cli.engine.services.interfaces.harness_prerequisites_interface import (
    HarnessPrerequisitesInterface,
)
from vibey.infrastructure.engine.services.executable_locator import ExecutableLocator
from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
    ExecutableLocatorInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.test_harness_settings_interface import (
        TestHarnessSettingsInterface,
    )


class HarnessPrerequisites(HarnessPrerequisitesInterface):
    def __init__(self, *, locator: ExecutableLocatorInterface | None = None) -> None:
        self._locator = locator or ExecutableLocator()

    def check(self, settings: TestHarnessSettingsInterface) -> str | None:
        try:
            settings.state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            with settings.lock_path.open("a"):
                pass
        except OSError as exc:
            return f"no writable state_dir {settings.state_dir} ({exc.strerror})"
        name = settings.command[0]
        if self._locator.which(name) is None:
            return f"the test command's executable {name!r} is not on PATH"
        return None
