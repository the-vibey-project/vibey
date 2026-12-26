# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import platform
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class QwenloopComposition:
    """What the command line reads from the machine it runs on: tool lookup, operating
    system and process run. Each default is read when the value is built, not at import."""

    which: Callable[[str], str | None] = field(default_factory=lambda: shutil.which)
    system: Callable[[], str] = field(default_factory=lambda: platform.system)
    run: Callable[..., subprocess.CompletedProcess[str]] = field(
        default_factory=lambda: subprocess.run
    )
