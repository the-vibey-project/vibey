# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class UnknownAcpSession(VibeyError):
    """No session of this principal's, under this folder, has that id. Said the same way
    whether the session does not exist, belongs to another principal or was kept under another
    folder, so a guessed id learns nothing."""
