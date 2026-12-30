# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.models.unstarted_command import UnstartedCommand


class GateCommandUnstartable(Exception):
    """A phase's checks could not be run at all, so they neither passed nor failed."""

    def __init__(self, commands: tuple[UnstartedCommand, ...]) -> None:
        super().__init__(", ".join(command.command for command in commands))
        self.commands = commands
