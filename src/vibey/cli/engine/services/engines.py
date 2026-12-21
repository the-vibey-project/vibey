# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING

from vibey.cli.engine.services.engines_presenter import EnginesPresenter
from vibey.cli.engine.services.interfaces.engines_interface import EnginesInterface

if TYPE_CHECKING:
    from vibey.cli.engine.services.engines_command import EnginesCommand


class Engines(EnginesInterface):
    """`vibey engines`: engine health, circuit breakers and selection, as a table or as JSON.

    The per-engine document is the one `vibey status --json` already carried under `circuits` (and
    the hub's status route returns): `StatusPresenter` now calls this, so the two cannot disagree
    about what an engine's health is (doctrine 7). `--json` prints one document on stdout; a
    message, such as there being no project, goes to stderr and the exit code is the text form's.
    """

    @classmethod
    @functools.cache
    def engines_presenter(cls) -> EnginesPresenter:
        return EnginesPresenter()

    @classmethod
    @functools.cache
    def engines(cls) -> EnginesCommand:
        from vibey.cli.engine.services.engines_command import EnginesCommand

        return EnginesCommand()

    """The command `vibey engines` runs. Annotated with the interface so `mypy --strict` checks the
class against its declared seam."""
