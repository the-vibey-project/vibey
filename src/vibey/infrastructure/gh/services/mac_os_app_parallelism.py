# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import time
from collections.abc import Callable

from vibey.infrastructure.gh.services.interfaces.mac_os_app_parallelism_interface import (
    MacOsAppParallelismInterface,
)
from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
    OllamaClientInterface,
)
from vibey.infrastructure.gh.services.interfaces.runner_parallelism_interface import (
    RunnerParallelismInterface,
)
from vibey.infrastructure.gh.services.slots import Slots


class MacOSAppParallelism(MacOsAppParallelismInterface, RunnerParallelismInterface):
    """The Ollama macOS app's parallelism: a `launchctl` environment variable the app hands
    its server, applied by quitting the app and opening it again.

    Beware what a relaunch does besides: the app applies any update it has staged, so the
    runner that comes back may be a different version -- which makes this device's evidence
    stale (its fingerprint names the runner version) and falls back to one until it is
    measured again. That is the gate working, not a failure; it is why the calibration
    itself never uses this and runs its own `ollama serve` instead.
    """

    VARIABLE = "OLLAMA_NUM_PARALLEL"

    def __init__(
        self,
        client: OllamaClientInterface,
        *,
        app: str = "Ollama",
        run: Slots.Runner | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        timeout_s: float = 120.0,
    ) -> None:
        self._client = client
        self._app = app
        self._run = run or Slots._run
        self._sleep = sleep
        self._clock = clock
        self._timeout_s = timeout_s

    def current(self) -> int | None:
        raw = self._run(["launchctl", "getenv", self.VARIABLE]).strip()
        return int(raw) if raw.isdigit() else None

    def _until(self, answering: bool) -> bool:
        deadline = self._clock() + self._timeout_s
        while self._clock() < deadline:
            if bool(self._client.version()) == answering:
                return True
            self._sleep(1.0)
        return False

    def apply(self, parallel: int) -> None:
        if parallel > 1:
            self._run(["launchctl", "setenv", self.VARIABLE, str(parallel)])
        else:
            # One is Ollama's own default; unset rather than pinned, as the app ships.
            self._run(["launchctl", "unsetenv", self.VARIABLE])
        self._run(["osascript", "-e", f'quit app "{self._app}"'])
        self._until(answering=False)
        self._run(["open", "-a", self._app])
        if not self._until(answering=True):
            raise RuntimeError(
                f"the {self._app} app did not answer at {self._client.base_url} after a restart"
            )
