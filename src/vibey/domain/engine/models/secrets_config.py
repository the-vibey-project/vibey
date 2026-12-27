# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SecretsConfig:
    """`[secrets]`: the Secrets surface (sovereign default: OpenBao).

    `required`: the secret keys a project's work needs; the startup preflight's
    information probe checks each one is present (#134).
    """

    url: str | None = None
    token: str | None = None
    required: tuple[str, ...] = ()
