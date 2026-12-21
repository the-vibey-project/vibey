# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class SessionEventConflict(VibeyError):
    """A session's log already holds another event at that `seq`, or the session was already
    kept under another folder. The log is append-only, so nothing is overwritten."""
