# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import subprocess  # nosec B404 -- fixed argv, never shell=True
from collections.abc import Callable, Sequence
from typing import Final

from vibey.infrastructure.engine.services.interfaces.state_key_support_interface import (
    StateKeySupportInterface,
)


class StateKeySupport(StateKeySupportInterface):
    """StateKeyStore: where the state key is kept on this machine (ADR-0086).

    The key is looked for in order: `VIBEY_STATE_KEY` (a runner gets it from the repository's
    `VIBEY_STATE_KEY` secret), then the macOS keychain (service `dev.vibey.state`, account the
    repository), then the key file, which must be readable by its owner alone. `vibey state
    key --new` makes one where it would be found first on this machine -- the keychain on macOS,
    the key file elsewhere -- and refuses when one exists anywhere: replacing a key makes every
    state sealed under it unreadable, so it is never done by a command that could be re-run.
    """

    KEYCHAIN_SERVICE: Final[str] = "dev.vibey.state"

    SECURITY: Final[str] = "/usr/bin/security"

    Runner = Callable[[Sequence[str], str | None], tuple[int, str]]

    @staticmethod
    def run_security(argv: Sequence[str], stdin: str | None) -> tuple[int, str]:
        """Runs `security`. Module-level: it is the one seam the key store's tests replace."""
        done = subprocess.run(  # nosec B603 -- an argument vector, never a shell
            list(argv), input=stdin, capture_output=True, text=True, check=False
        )
        return done.returncode, done.stdout
