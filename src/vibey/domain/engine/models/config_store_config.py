# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ConfigStoreConfig:
    """`[config_store]`: application configuration storage (default: Infisical)."""

    url: str | None = None
    token: str | None = None
    project_id: str | None = None
    environment: str = "dev"
