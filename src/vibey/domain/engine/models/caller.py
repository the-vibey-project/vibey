# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Caller:
    """The account a request runs as: the process's uid, and that uid's account name
    from the password database -- never an environment variable, which the caller
    sets for itself."""

    uid: int
    name: str
