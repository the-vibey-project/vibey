# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re

from vibey.cli.engine.services.doctor_finding import DoctorFinding
from vibey.cli.engine.services.interfaces.doctor_line_parser_interface import (
    DoctorLineParserInterface,
)


class DoctorLineParser(DoctorLineParserInterface):
    """Reads a section's line in the one grammar those sections share."""

    #: `MARK name detail`, the grammar of the sabbath, supervisor, host-health, database,
    #: hub-exposure and gate-notice sections.
    MARKED = re.compile(r"(PASS|WARN|FAIL|UNKNOWN)\s+(\S+)\s*(.*)")
    #: `name MARK: detail`, the Ollama residency line (`OK` and `SKIP` as well).
    NAMED = re.compile(r"(\S+)\s+(WARN|OK|SKIP):\s*(.*)")

    def parse(self, text: str) -> DoctorFinding:
        marked = self.MARKED.fullmatch(text)
        if marked:
            return DoctorFinding(marked.group(2), marked.group(1), marked.group(3).strip())
        named = self.NAMED.fullmatch(text)
        if named:
            return DoctorFinding(named.group(1), named.group(2), named.group(3).strip())
        return DoctorFinding(None, None, text, line=text)
