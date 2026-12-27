# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An installer whose reports say why it was chosen (#617)."""

from __future__ import annotations

from dataclasses import replace

from vibey.application.engine.services.interfaces.dependency_installer_interface import (
    DependencyInstallerInterface,
)
from vibey.domain.engine.models.dependency_report import DependencyReport
from vibey.infrastructure.engine.services.interfaces.reasoned_installer_interface import (
    ReasonedInstallerInterface,
)


class ReasonedInstaller(ReasonedInstallerInterface):
    def __init__(self, installer: DependencyInstallerInterface, reason: str) -> None:
        self.key = installer.key
        self._installer = installer
        self._reason = reason

    def check(self) -> DependencyReport:
        return self._prefixed(self._installer.check())

    def install(self) -> DependencyReport:
        return self._prefixed(self._installer.install())

    def _prefixed(self, report: DependencyReport) -> DependencyReport:
        return replace(report, detail=f"{self._reason}; {report.detail}")
