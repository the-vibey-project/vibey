# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.cli.engine.services.interfaces.loops_interface import LoopsInterface
from vibey.cli.engine.services.loops_presenter import LoopsPresenter

if TYPE_CHECKING:
    from vibey.cli.engine.services.loops_command import LoopsCommand


class Loops(LoopsInterface):
    """`vibey loops`: the two loops, their engines by effort, and what each can do.

    What a person or an editor needs to pick a loop, then an effort, then a model, and to run an
    engine within one tier: every engine vibey knows grouped by the loop its tier puts it in
    (sub-doctrine 8.c), every effort with the argv it passes and what it really achieves, the
    escalation ladder, and each engine's run, control and event facts and the environment
    names it reads. All of it is data vibey already holds -- the descriptors, the effort
    vocabulary, and the local switches read as `vibey doctor` reads them (the environment
    first, then `./vibey.toml`) -- so it needs no database and no network. The human reading
    comes first; `--json` is the document a client reads (doctrine 7).
    """

    MALFORMED_SETTING: Final = (
        "is malformed; `vibey loops` names the setting and never prints its value, which can "
        "carry a credential (a URL's user:token@)"
    )

    """Why `vibey loops` stopped, said without the setting's value (contract amendment 6)."""

    @classmethod
    @functools.cache
    def loops_presenter(cls) -> LoopsPresenter:
        return LoopsPresenter()

    @classmethod
    @functools.cache
    def loops(cls) -> LoopsCommand:
        from vibey.cli.engine.services.loops_command import LoopsCommand

        return LoopsCommand()

    """The command `vibey loops` runs. Annotated with the interface so `mypy --strict` checks the
class against its declared seam."""
