# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ScopedDefault:
    """The default to declare, and -- when it was rewritten -- what and why."""

    default: str
    #: The model's own default when it was rewritten; None when it stands.
    model_default: str | None = None
    #: One sentence a reader can check against the question and the intake.
    reason: str | None = None

    @property
    def rewritten(self) -> bool:
        return self.model_default is not None
