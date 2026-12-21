# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.redaction_class import RedactionClass


@dataclass(frozen=True, slots=True)
class Redaction:
    """One value that was replaced, and why."""

    path: str
    kind: RedactionClass
