# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Projects` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.projects_command_interface import (
        ProjectsCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.projects_presenter_interface import (
        ProjectsPresenterInterface,
    )


@runtime_checkable
class ProjectsInterface(Protocol):
    @classmethod
    def projects_presenter(cls) -> ProjectsPresenterInterface: ...

    @classmethod
    def projects(cls) -> ProjectsCommandInterface: ...
