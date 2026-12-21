# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class Capability(StrEnum):
    SAVEPOINTS = "savepoints"
    UNWIND = "unwind"
    STRUCTURED_VERDICT = "structured_verdict"
    MID_RUN_PROMPT = "mid_run_prompt"
    MID_RUN_MODEL = "mid_run_model"
    MID_RUN_EFFORT = "mid_run_effort"
    ATTACHMENTS = "attachments"
    SLASH_COMMANDS = "slash_commands"
    WEB_SEARCH = "web_search"
    SNAPSHOT = "snapshot"
    SANDBOX = "sandbox"
