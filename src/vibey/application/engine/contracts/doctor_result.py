# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Literal

type DoctorMark = Literal["PASS", "WARN", "FAIL", "UNKNOWN"]


@dataclass(frozen=True, slots=True)
class DoctorResult:
    """One finding of a doctor check: its mark, the name of what was checked and why.

    `lines` is the text the check printed for this finding, exactly as it printed it (a
    continuation line included), so `vibey doctor` can print it again byte for byte; it is
    empty for a finding the check only implied (a section that failed without a `FAIL`
    line). Every field is the machine's own text, not the operator's: shown to an editor, it
    goes through `UntrustedTextInterface` like any other text vibey did not write itself."""

    mark: DoctorMark
    name: str
    detail: str
    lines: tuple[str, ...] = ()
