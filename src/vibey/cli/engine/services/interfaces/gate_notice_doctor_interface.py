# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class GateNoticeDoctorInterface(Protocol):
    """`vibey doctor`'s gate-notices line."""

    async def line(self) -> str:
        """`PASS`, `WARN` (gates nobody will be told about) or `UNKNOWN`, never raising."""
        ...
