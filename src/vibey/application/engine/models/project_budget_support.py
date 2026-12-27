# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class ProjectBudgetSupport:
    """The one path every read and every change of a project's budget takes (`vibey budget`).

    A budget is read the way the brake reads it, never as a second opinion: the caps
    through `LedgerBudgetSource.caps_from_config`, the spend through
    `LedgerBudgetSource.current`, over the project's own ledger. That ledger is read once
    per project, and the one read gives both the spend and the history of the caps.

    A change is checked before anything is written -- a value that is not a cap, a request
    that names no cap, a label that cannot be recorded -- and refused whole. The store then
    writes the config and appends one `BudgetCapChanged` event per changed cap, in one
    transaction. Who changed it is recorded twice: `by`, the name the caller gave (the
    account's own when it gave none), and `account`, the operating system's name for the
    account that ran the command. `by` is a label for the record, not an authority, and
    nothing here admits or refuses on it: whoever can run vibey against this database can
    already write a project's config, as `vibey new` does. The record is what makes every
    change answerable.
    """

    BUDGET_GATE_KIND: Final = "budget_exhausted"

    """The kind of gate the brake parks a BUILD session on (`build_implement_handler.py`)."""
