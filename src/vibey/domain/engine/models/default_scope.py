# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class DefaultScope(StrEnum):
    """`[design.interview] default_scope`: whose appetite a declared default follows."""

    #: A scope-widening question's affirmative default is rewritten to "No".
    NARROWEST = "narrowest"
    #: The model's default is recorded as the model wrote it.
    MODEL = "model"
