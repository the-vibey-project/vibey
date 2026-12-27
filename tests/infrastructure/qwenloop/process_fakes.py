# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory stand-ins for the model server's process seams."""

from collections.abc import Sequence
from typing import IO


class FakeSpawner:
    """Records each launch and hands out the scripted pid; starts nothing."""

    def __init__(self, pid: int = 42) -> None:
        self.pid = pid
        self.launched: list[tuple[str, ...]] = []

    async def spawn(self, argv: Sequence[str], *, log: IO[bytes]) -> int:
        self.launched.append(tuple(argv))
        return self.pid


class FakeProcessGroup:
    """A group that stays alive until `dies_on` is signalled; `gone` is already dead."""

    def __init__(self, *, running: bool = True, gone: bool = False) -> None:
        self.running = running
        self.gone = gone
        self.signals: list[tuple[int, int]] = []

    def alive(self, pid: int) -> bool:
        return self.running

    def signal(self, pid: int, signum: int) -> None:
        if self.gone:
            raise ProcessLookupError
        self.signals.append((pid, signum))


class FakePorts:
    def __init__(self, port: int = 1234) -> None:
        self.port = port

    def free_port(self) -> int:
        return self.port


async def no_wait(_seconds: float) -> None:
    return None
