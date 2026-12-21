# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.cli.engine.models.family_view import FamilyView
from vibey.cli.engine.models.installed_view import InstalledView


@dataclass(frozen=True, slots=True)
class ModelsReport:
    families: tuple[FamilyView, ...]
    ollama_url: str
    installed: tuple[InstalledView, ...]
    problem: str | None
