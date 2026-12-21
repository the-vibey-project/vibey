# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING

from vibey.cli.engine.services.cost_presenter import CostPresenter
from vibey.cli.engine.services.interfaces.cost_interface import CostInterface

if TYPE_CHECKING:
    from vibey.cli.engine.services.cost_command import CostCommand


class Cost(CostInterface):
    """`vibey cost`: the cycle's spend against the caps the budget brake enforces.

    The caps, the spend and whether a cap is reached are `vibey budget show --json`'s own document
    (`BudgetPresenter.document`), not a second reading of them, with `history` left out because
    `cost` has never shown it. The per-engine figure is each engine's metered BUILD-session spend,
    which accumulates across cycles and leaves DESIGN out; the document names it
    `cost_usd_all_cycles` for that reason, where the database column (and `engines --json`, and the
    hub, which share it) call it `cost_usd_cycle`. The count is how often rotation selected the
    engine, which is not a turn count.
    """

    @classmethod
    @functools.cache
    def cost_presenter(cls) -> CostPresenter:
        return CostPresenter()

    @classmethod
    @functools.cache
    def cost(cls) -> CostCommand:
        from vibey.cli.engine.services.cost_command import CostCommand

        return CostCommand()

    """The command `vibey cost` runs. Annotated with the interface so `mypy --strict` checks the
class against its declared seam."""
