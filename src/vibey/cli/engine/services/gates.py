# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.cli.engine.services.interfaces.gates_interface import GatesInterface

if TYPE_CHECKING:
    from vibey.cli.engine.services.gates_command import GatesCommand
    from vibey.cli.engine.services.gates_presenter import GatesPresenter


class Gates(GatesInterface):
    """`vibey gates`: every open gate, oldest first, with the command that answers it.

    A gate is a job parked on a question only a person can answer (ADR-0009). Finding one used
    to take a SQL query against `human_gate`. This lists them instead -- every project's, or
    one project's -- with the project's name, the gate's kind and prompt, and `answer_with`,
    the exact `vibey answer` command for it (`vibey.cli.engine.services.gate_answers`). The human reading comes
    first; `--json` is the same list for a program, `{"gates": [...]}`, and the VS Code
    extension reads its keys (doctrine 7).
    """

    DEFAULT_PROMPT_WIDTH: Final = 80

    """The column a gate's prompt is wrapped at in the human reading. The command line never
wraps: it has to paste as one line."""

    @classmethod
    @functools.cache
    def gates_presenter(cls) -> GatesPresenter:
        from vibey.cli.engine.services.gates_presenter import GatesPresenter

        return GatesPresenter()

    @classmethod
    @functools.cache
    def gates(cls) -> GatesCommand:
        from vibey.cli.engine.services.gates_command import GatesCommand

        return GatesCommand()

    """The command `vibey gates` runs. Annotated with the interface so `mypy --strict` checks the
class against its declared seam."""
