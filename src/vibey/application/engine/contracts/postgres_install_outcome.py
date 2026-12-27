# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PostgresInstallOutcome:
    """What an install did. `needs_password` is true when `sudo -n` refused for want of a
    password, which vibey never asks for or types: the operator runs the install instead.
    `still_running` is described at its field."""

    ok: bool
    detail: str
    needs_password: bool
    still_running: bool = False
    """A command overran its bound (`[acp] install_timeout_seconds`) and could not be confirmed
    stopped: the install may still be changing the computer, so it is not reported as failed."""
