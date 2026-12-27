# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class CommandSeverity(StrEnum):
    """Why a command is blocked, as a caller that must report or route it needs to say."""

    DESTRUCTIVE = "destructive"
    """It destroys state that cannot be recovered from inside the run."""
    ESCAPES_SCOPE = "escapes_scope"
    """It writes or deletes outside the worktree the run was given."""
    UNTRUSTED_CODE = "untrusted_code"
    """It runs code fetched at that moment, unread."""
