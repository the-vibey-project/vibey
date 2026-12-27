# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where `vibey doctor` puts what it finds: the lines it has always printed, or one document.

`doctor` printed at least five kinds of line, and none of them was data: an engine's preflight,
`MARK name detail` from the sabbath, supervisor, host-health and database sections, the Ollama
line, the PostgreSQL line, and free `note:` lines. `--json` (#1686) must not read those back out
of text with a pattern that could match the wrong thing and report a pass nobody observed
(sub-doctrine 12.e). So each emission carries the exact text it has always had and, where the
caller held the structure (an engine's fields, a conformance check, a PostgreSQL status, a
cluster check), the structure itself. `TextDoctorOutput` prints the text and nothing else, so the
text form is unchanged. `JsonDoctorOutput` keeps the structure.

Only the sections that already return or print text in the `MARK name detail` grammar are read
back, by one parser over that one grammar; a line it does not recognise is kept verbatim as a
finding with no mark, never dropped. A line that starts with whitespace continues the finding
before it. `--json` changes the output only, never what runs or the exit code.
"""

from __future__ import annotations

from dataclasses import dataclass

from vibey.cli.engine.services.interfaces.doctor_finding_interface import DoctorFindingInterface


@dataclass(frozen=True)
class DoctorFinding(DoctorFindingInterface):
    """One check's result. `line` is set only when the text fit no grammar, and is then the
    verbatim line (with `name` and `mark` None)."""

    name: str | None
    mark: str | None
    detail: str
    line: str | None = None

    def document(self) -> dict[str, object]:
        found: dict[str, object] = {"name": self.name, "mark": self.mark, "detail": self.detail}
        if self.line is not None:
            found["line"] = self.line
        return found
