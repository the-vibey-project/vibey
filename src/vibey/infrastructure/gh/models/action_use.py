# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for pinning every `uses:` reference to a commit SHA (vibey ADR-0016).

`vibey.infrastructure.gh.services.pin_actions` supplies the class. `ActionUse` is declared beside the port, as
`NightlyVerdict` is, so a test double needs nothing from the implementation.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ActionUse:
    """One `uses:` reference that is not pinned to a commit: where it is, and what it names.

    `action` is `owner/repo` or `owner/repo/path` (a composite action in a subdirectory, or a
    reusable workflow such as `owner/repo/.github/workflows/x.yml`); `ref` is the tag, branch
    or other name after the `@`.
    """

    path: Path
    line: int
    action: str
    ref: str
