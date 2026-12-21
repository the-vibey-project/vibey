# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class RunControlCommand(StrEnum):
    STOP = "stop"
    WIND_DOWN = "wind_down"
    PROMPT_NOW = "prompt-now"
    PROMPT_AT_BREAK = "prompt-at-break"
    SUPERSEDE = "supersede"
