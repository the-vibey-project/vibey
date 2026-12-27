# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import functools
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final
from uuid import UUID

import typer

from vibey.application.engine.models.project_budget_support import ProjectBudgetSupport
from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.gate_answer_commands import GateAnswerCommands
from vibey.cli.engine.services.gate_answers import GateAnswers
from vibey.cli.engine.services.interfaces.budget_support_interface import BudgetSupportInterface
from vibey.cli.engine.services.interfaces.gate_answer_commands_interface import (
    GateAnswerCommandsInterface,
)
from vibey.cli.engine.services.show_by_default import ShowByDefault
from vibey.cli.engine.services.ultra_command import UltraCommand
from vibey.domain.engine.models.cap_field import CapField

if TYPE_CHECKING:
    from vibey.cli.engine.services.budget_command import BudgetCommand
    from vibey.cli.engine.services.budget_presenter import BudgetPresenter


class BudgetSupport(BudgetSupportInterface):
    """`vibey budget`: a project's caps and this cycle's spend against them, and a way to
    add, change and remove the caps after the project exists.

    `vibey budget [PROJECT_ID]` shows one project (the latest by default); `--all` shows
    every project, newest first. `set` gives a cap a value and `clear` removes one, which
    leaves the project uncapped for it. The caps stay in the project's config, the one place
    the brake reads them, and the spend is the same ledger sum `vibey cost` and the worker
    use: this command is never a second opinion. Every change is recorded on the project's
    ledger as `BudgetCapChanged`, in the same transaction as the config it describes, and
    the history shown here is read back from those events.

    The human reading is one short block per project; `--json` is the same budget for a
    program -- the shape a client reads, a fixed contract (doctrine 7).
    """

    _CAP_NAMES: Final = {
        CapField.MAX_CYCLE_DOLLARS.value: "dollar cap",
        CapField.MAX_CYCLE_TURNS.value: "turn cap",
    }

    RESUME_UNDER_THE_STORED_CAPS: Final[GateAnswerCommandsInterface] = GateAnswerCommands(
        {ProjectBudgetSupport.BUDGET_GATE_KIND: GateAnswers.any_answer()}
    )

    """`vibey gates`' renderer, with the one rule that differs after a cap change. There it
answers a `budget_exhausted` gate with a grant for that one job; once the stored cap has
changed, any answer resumes the job under it, so the answer is `--raw '{}'`."""

    @classmethod
    @functools.cache
    def budget_presenter(cls) -> BudgetPresenter:
        from vibey.cli.engine.services.budget_presenter import BudgetPresenter

        return BudgetPresenter()

    @classmethod
    @functools.cache
    def budget(cls) -> BudgetCommand:
        from vibey.cli.engine.services.budget_command import BudgetCommand

        return BudgetCommand()

    """The command `vibey budget` runs. Annotated with the interface so `mypy --strict`
checks the class against its declared seam."""

    budget_app = typer.Typer(
        name="budget",
        cls=ShowByDefault,
        help="See a project's caps and this cycle's spend against them, and add, change or "
        "remove the caps. With no subcommand, shows the latest project's budget.",
    )

    ProjectArgument = Annotated[
        UUID | None,
        typer.Argument(help="The project; defaults to the most recently created one."),
    ]

    ByOption = Annotated[
        str | None,
        typer.Option(
            "--by",
            help="The name this change is recorded under, for a tool that runs the command "
            "(it names itself). Defaults to the account running it. A "
            "label for the record, not a permission: the account is recorded beside it.",
        ),
    ]

    @staticmethod
    @budget_app.command("show")
    def budget_show(
        project_id: BudgetSupport.ProjectArgument = None,
        all_projects: Annotated[
            bool, typer.Option("--all", help="Every project's budget, newest project first.")
        ] = False,
        as_json: Annotated[
            bool,
            typer.Option(
                "--json",
                help="Print JSON instead: one object, or with --all an array of them "
                "(project_id, name, cycle, caps, spend, exhausted, history).",
            ),
        ] = False,
    ) -> None:
        """Show the caps, this cycle's spend against them, and every change to the caps."""
        with Errors.guard():
            asyncio.run(
                BudgetSupport.budget().show(project_id, all_projects=all_projects, as_json=as_json)
            )

    @staticmethod
    @budget_app.command("set")
    def budget_set(
        project_id: BudgetSupport.ProjectArgument = None,
        max_cycle_dollars: Annotated[
            float | None,
            typer.Option(
                "--max-cycle-dollars",
                help="Cap on engine spend per cycle, in dollars: a number above zero.",
            ),
        ] = None,
        max_cycle_turns: Annotated[
            int | None,
            typer.Option(
                "--max-cycle-turns",
                help="Cap on engine turns per cycle: a whole number above zero.",
            ),
        ] = None,
        by: BudgetSupport.ByOption = None,
    ) -> None:
        """Add or change a cap.

        A cap at or below this cycle's spend is allowed: the next BUILD session then parks a
        budget_exhausted gate, and the command says so.
        """
        with Errors.guard():
            asyncio.run(
                BudgetSupport.budget().set(
                    project_id, max_dollars=max_cycle_dollars, max_turns=max_cycle_turns, by=by
                )
            )

    @staticmethod
    @budget_app.command("clear")
    def budget_clear(
        project_id: BudgetSupport.ProjectArgument = None,
        dollars: Annotated[bool, typer.Option("--dollars", help="Remove the dollar cap.")] = False,
        turns: Annotated[bool, typer.Option("--turns", help="Remove the turn cap.")] = False,
        both: Annotated[bool, typer.Option("--all", help="Remove both caps.")] = False,
        by: BudgetSupport.ByOption = None,
    ) -> None:
        """Remove a cap: the project is uncapped for it, as if it had never been set."""
        with Errors.guard():
            asyncio.run(
                BudgetSupport.budget().clear(
                    project_id, dollars=dollars, turns=turns, both=both, by=by
                )
            )

    @staticmethod
    @budget_app.command("no-cap")
    def budget_no_cap(
        project_id: BudgetSupport.ProjectArgument = None,
        by: BudgetSupport.ByOption = None,
        toml: Annotated[
            Path, typer.Option("--toml", help="The vibey.toml that records the declaration.")
        ] = Path("vibey.toml"),
    ) -> None:
        """Declare no cap for ULTRA runs: two warnings and a typed phrase, in a terminal on
        the host (sub-doctrine 8.b). Withdrawn by `vibey budget cap`."""
        with Errors.guard():
            asyncio.run(UltraCommand.ultra().no_cap(project_id, by=by, toml=toml))

    @staticmethod
    @budget_app.command("cap")
    def budget_cap(
        project_id: BudgetSupport.ProjectArgument = None,
        by: BudgetSupport.ByOption = None,
        toml: Annotated[
            Path, typer.Option("--toml", help="The vibey.toml that records the declaration.")
        ] = Path("vibey.toml"),
    ) -> None:
        """Withdraw the no-cap declaration: one action, binding at the next ULTRA pass."""
        with Errors.guard():
            asyncio.run(UltraCommand.ultra().keep_cap(project_id, by=by, toml=toml))
