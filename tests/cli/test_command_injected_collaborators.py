# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Each `vibey` command uses the presenter (and parser) it is handed rather than building its own."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from vibey.cli.engine.services.ledger_search_command import LedgerSearchCommand
from vibey.cli.engine.services.retry_command import RetryCommand

_COMMANDS = [
    "abandon_command.AbandonCommand",
    "budget_command.BudgetCommand",
    "cost_command.CostCommand",
    "engines_command.EnginesCommand",
    "gate_reminders_command.GateRemindersCommand",
    "gates_command.GatesCommand",
    "ledger_export_command.LedgerExportCommand",
    "ledger_site_command.LedgerSiteCommand",
    "loops_command.LoopsCommand",
    "projects_command.ProjectsCommand",
    "queue_command.QueueCommand",
]


@pytest.mark.parametrize("path", _COMMANDS)
def test_a_command_uses_the_presenter_it_is_given(path: str) -> None:
    module_name, class_name = path.split(".")
    cls: Any = getattr(
        importlib.import_module(f"vibey.cli.engine.services.{module_name}"), class_name
    )
    presenter = object()
    assert cls(presenter=presenter)._presenter is presenter


def test_ledger_search_uses_the_bounds_and_presenter_it_is_given() -> None:
    bounds, presenter = object(), object()
    command: Any = LedgerSearchCommand(bounds=bounds, presenter=presenter)  # type: ignore[arg-type]
    assert command._bounds is bounds
    assert command._presenter is presenter


def test_the_retry_command_is_built_once_with_its_worker_collaborators() -> None:
    command = RetryCommand.retry()
    assert isinstance(command, RetryCommand)
    assert RetryCommand.retry() is command
