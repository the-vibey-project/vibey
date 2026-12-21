# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class ToolProtocol(StrEnum):
    """How tool calls travel between the runner and the model."""

    # Native tool-calling where the model's server reports it, the text protocol where it
    # positively reports it does not. The default.
    AUTO = "auto"
    NATIVE = "native"
    # Calls written in the conversation: for a model that has no native tool-calling.
    TEXT = "text"
