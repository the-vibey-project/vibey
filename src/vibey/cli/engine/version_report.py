# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey --version` and `vibey -v`: the engine's version, one line.

The line used to be followed by a second one for the `krypton-app` distribution (ADR-0069). The
apps are retired (ADR-0108, ACP is the primary interface), so the engine is the only half of the
pair left to report.
"""

from typing import Final

from vibey import __version__
from vibey.cli.engine.interfaces.version_report_interface import VersionReportInterface


class VersionReport(VersionReportInterface):
    """Reads the engine's own version."""

    def lines(self) -> tuple[str]:
        return (f"vibey-engine {__version__}",)


VERSION_REPORT: Final[VersionReportInterface] = VersionReport()
