# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
import pwd

from vibey.domain.engine.models.caller import Caller
from vibey.infrastructure.engine.services.interfaces.process_caller_interface import (
    ProcessCallerInterface,
)


class ProcessCaller(ProcessCallerInterface):
    """The account this process runs as, from the operating system."""

    def current(self) -> Caller:
        uid = os.getuid()
        try:
            name = pwd.getpwuid(uid).pw_name
        except KeyError:
            name = f"uid-{uid}"
        return Caller(uid=uid, name=name)
