# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DesignQuestion:
    question_id: str
    text: str
    default: str
    blocking: bool
    #: The model's own default, kept when the declared one was narrowed; None otherwise.
    model_default: str | None = None
    #: Why the default was narrowed, when it was.
    default_reason: str | None = None
