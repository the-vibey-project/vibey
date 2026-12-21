# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `vibey` the web tools run is the family's one finder (SP-LOOPS Phase 6): its behaviour is
proven in `vibey.bootstrap.runners.package_facade`'s own suite; this runner's import path names the same object."""

from vibey.infrastructure.qwenloop.interfaces import VibeyCommandInterface
from vibey.infrastructure.qwenloop.vibey_command import VIBEY_COMMAND, VibeyCommand
from vibey.infrastructure.runners import vibey_command as common


def test_this_runners_vibey_command_is_the_familys_own() -> None:
    assert VibeyCommand is common.VibeyCommand
    assert VIBEY_COMMAND is common.VIBEY_COMMAND
    assert isinstance(VIBEY_COMMAND, VibeyCommandInterface)
