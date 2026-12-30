# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `vibey config` command group."""

from typing import Protocol

from vibey.cli.engine.services.interfaces.config_command_interface import ConfigCommandInterface


class ConfigSupportInterface(Protocol):
    def config_command(self) -> ConfigCommandInterface:
        """The command the group's verbs run."""
        ...
