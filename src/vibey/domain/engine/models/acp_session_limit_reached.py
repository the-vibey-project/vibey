# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class AcpSessionLimitReached(VibeyError):
    """The hub keeps no more for this principal: it holds `[acp] sessions_max` sessions, or the
    session holds `[acp] session_events_max` events. Nothing kept is dropped or changed."""
