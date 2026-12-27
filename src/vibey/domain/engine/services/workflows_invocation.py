# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence

from vibey.domain.engine.services.interfaces.workflows_invocation_interface import (
    WorkflowsInvocationInterface,
)


class WorkflowsInvocation(WorkflowsInvocationInterface):
    """Reads `-w`/`--workflows` out of vibey's leading global options. Pure.

    Declared by `interfaces/remote_command_interface.py::WorkflowsInvocationInterface`.

    Only the options before the command are vibey's own; a `-w` after it belongs to the
    command (the flag means something else there, or nothing), so it is left alone. A
    cluster of short flags (`-vw`) is read flag by flag, as the parser does.
    """

    def split(self, argv: Sequence[str]) -> tuple[bool, tuple[str, ...]]:
        """Whether the command line asks for the workflows, and the command line without
        the flag."""
        from vibey.domain.engine.services.remote_command import RemoteCommand

        remote = False
        kept: list[str] = []
        tokens = list(argv)
        index = 0
        while index < len(tokens):
            arg = tokens[index]
            if arg == "--" or not arg.startswith("-") or arg == "-":
                break
            if arg in RemoteCommand.WORKFLOWS_FLAGS:
                remote = True
            elif arg in RemoteCommand.VALUE_OPTIONS:
                kept.extend(tokens[index : index + 2])
                index += 1
            elif not arg.startswith("--") and len(arg) > 2 and "w" in arg[1:]:
                remote = True
                rest = arg[1:].replace("w", "")
                if rest:
                    kept.append(f"-{rest}")
            else:
                kept.append(arg)
            index += 1
        kept.extend(tokens[index:])
        return remote, tuple(kept)
