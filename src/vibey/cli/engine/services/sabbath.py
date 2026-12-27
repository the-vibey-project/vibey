# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.cli.engine.services.interfaces.sabbath_interface import SabbathInterface

if TYPE_CHECKING:
    from vibey.cli.engine.services.sabbath_command import SabbathCommand


class Sabbath(SabbathInterface):
    """`vibey sabbath`, and the Sabbath at the command line (sub-doctrine 8.i; ADR-0070).

    From sundown Friday to sundown Saturday a command that would set vibey writing code
    declines: it says why and when it resumes, and exits 75 (EX_TEMPFAIL, "try again later")
    -- paused, not failed (10.f). Reading commands (`status`, `projects`, `gates`, `doctor`,
    this one) are never held.
    """

    EXIT_RESTING: Final = 75

    @classmethod
    @functools.cache
    def sabbath(cls) -> SabbathCommand:
        from vibey.cli.engine.services.sabbath_command import SabbathCommand

        return SabbathCommand()
