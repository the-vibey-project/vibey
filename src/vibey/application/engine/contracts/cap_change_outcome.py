# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.services.interfaces.cap_change_interface import CapChangeInterface


@dataclass(frozen=True, slots=True)
class CapChangeOutcome:
    """What a budget store's write did: the project row as its transaction left it, and
    the changes it made -- none when the request left every cap as it was."""

    project: ProjectRecord
    changes: tuple[CapChangeInterface, ...] = ()
