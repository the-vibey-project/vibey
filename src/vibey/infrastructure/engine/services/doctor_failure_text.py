# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A failed `<engine> doctor`, cut down to what failed.

The runners print one line per check and the failing ones are rarely first, so
keeping the head of the output lost the reason (and ruled the engine out with
nothing to act on)."""

from __future__ import annotations

from typing import Final

from vibey.infrastructure.engine.services.interfaces.doctor_failure_text_interface import (
    DoctorFailureTextInterface,
)


class DoctorFailureText(DoctorFailureTextInterface):
    _MARK: Final = "✗ "
    _LIMIT: Final = 500

    def of(self, said: str) -> str:
        failed = [
            line.strip().removeprefix(self._MARK)
            for line in said.splitlines()
            if line.strip().startswith(self._MARK)
        ]
        return ("; ".join(failed) or said.strip())[: self._LIMIT]
