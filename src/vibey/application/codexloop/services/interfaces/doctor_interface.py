# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Doctor` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.codexloop.models.doctor_report import DoctorReport
    from vibey.application.codexloop.services.interfaces.doctor_environment_interface import (
        DoctorEnvironmentInterface,
    )


@runtime_checkable
class DoctorInterface(Protocol):
    @staticmethod
    def run_doctor(env: DoctorEnvironmentInterface, *, cwd: Path) -> DoctorReport: ...
