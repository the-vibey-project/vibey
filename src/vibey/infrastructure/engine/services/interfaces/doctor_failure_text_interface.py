# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DoctorFailureText` offers."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class DoctorFailureTextInterface(Protocol):
    def of(self, said: str) -> str:
        """The failing checks in one line, or ``said`` itself when it marks none."""
        ...
