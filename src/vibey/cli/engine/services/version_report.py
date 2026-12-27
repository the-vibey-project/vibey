# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey --version` and `vibey -v`: the engine's version, one line.

The line used to be followed by a second one for the `krypton-app` distribution (ADR-0069). The
apps are retired (ADR-0108, ACP is the primary interface), so the engine is the only half of the
pair left to report.
"""

from __future__ import annotations

import functools

from vibey.cli.engine.services.interfaces.version_report_interface import VersionReportInterface
from vibey.domain.engine.models.vibey_version import VibeyVersion


class VersionReport(VersionReportInterface):
    """Reads the engine's own version."""

    def lines(self) -> tuple[str]:
        return (f"vibey-engine {VibeyVersion.CURRENT}",)

    @classmethod
    @functools.cache
    def version_report(cls) -> VersionReport:
        return VersionReport()
