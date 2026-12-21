# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `vibey` the web tools run is the family's one finder (SP-LOOPS Phase 6): its behaviour is
proven in `vibey.bootstrap.runners.package_facade`'s own suite; this runner's import path names the same object."""

from vibey.infrastructure.runners.services.interfaces.vibey_command_interface import (
    VibeyCommandInterface,
)
from vibey.infrastructure.runners.services.vibey_command import VibeyCommand


def test_this_runners_vibey_command_is_the_familys_own() -> None:
    assert VibeyCommand is VibeyCommand
    assert VibeyCommand.vibey_command() is VibeyCommand.vibey_command()
    assert isinstance(VibeyCommand.vibey_command(), VibeyCommandInterface)
