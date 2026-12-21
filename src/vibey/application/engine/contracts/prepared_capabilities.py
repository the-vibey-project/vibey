# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class PreparedCapabilities:
    """One BUILD run's capability snapshot, resolved and written before its engine starts
    (SP-LOOPS Phase 4, R1, R3).

    ``document`` is the run's `capabilities.json`, inside ``folder``, the run's own 0700 folder
    in the person's snapshot folder; removing ``folder`` removes everything the run was given
    (R10). ``digest`` and the counts are what the ledger records. ``notices`` names each
    `[loops]` key the project's file carried and that was dropped: logged, never recorded."""

    document: Path
    folder: Path
    digest: str
    plugins: int
    skills: int
    skills_skipped: int
    mcp_local: int
    mcp_remote: int
    notices: tuple[str, ...]
