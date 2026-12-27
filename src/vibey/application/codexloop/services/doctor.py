# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

from vibey.application.codexloop.models.doctor_report import DoctorReport
from vibey.application.codexloop.services.interfaces.doctor_environment_interface import (
    DoctorEnvironmentInterface,
)
from vibey.application.codexloop.services.interfaces.doctor_interface import DoctorInterface


class Doctor(DoctorInterface):
    """Use case: pre-flight doctor checks before a long unattended run."""

    @staticmethod
    def run_doctor(env: DoctorEnvironmentInterface, *, cwd: Path) -> DoctorReport:
        return env.diagnose(cwd=cwd)
