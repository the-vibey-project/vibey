# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class SessionRequestRefused(VibeyError):
    """The hub refused a session request for good (a 4xx other than 429: a folder it does not
    accept, a body too large, a malformed event). Sending it again cannot help: that session's
    log stops, and every other session's goes on."""
