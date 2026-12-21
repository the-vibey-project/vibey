# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING

from vibey.cli.engine.services.interfaces.projects_interface import ProjectsInterface
from vibey.cli.engine.services.projects_presenter import ProjectsPresenter

if TYPE_CHECKING:
    from vibey.cli.engine.services.projects_command import ProjectsCommand


class Projects(ProjectsInterface):
    """`vibey projects`: every project, newest first, and how many gates wait on each.

    The project id is what every other command takes, and until this there was no command that
    printed one after `vibey new` had. The human reading is a small table; `--json` is the same
    list for a program, an array of objects whose keys a client reads (doctrine 7).
    An empty list is an answer, not a failure: both forms exit 0.
    """

    @classmethod
    @functools.cache
    def projects_presenter(cls) -> ProjectsPresenter:
        return ProjectsPresenter()

    @classmethod
    @functools.cache
    def projects(cls) -> ProjectsCommand:
        from vibey.cli.engine.services.projects_command import ProjectsCommand

        return ProjectsCommand()

    """The command `vibey projects` runs. Annotated with the interface so `mypy --strict` checks
the class against its declared seam."""
