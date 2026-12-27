# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
    OllamaClientInterface,
)
from vibey.infrastructure.gh.services.interfaces.runner_parallelism_interface import (
    RunnerParallelismInterface,
)
from vibey.infrastructure.gh.services.interfaces.systemd_parallelism_interface import (
    SystemdParallelismInterface,
)
from vibey.infrastructure.gh.services.slots import Slots


class SystemdParallelism(SystemdParallelismInterface, RunnerParallelismInterface):
    """The Linux (systemd) runner's parallelism, for Ubuntu 26.04 LTS (#1116): a drop-in
    holding `Environment=OLLAMA_NUM_PARALLEL=N`, then a daemon reload and a restart.

    Not yet exercised on a real Linux host. It never asks for a password (`sudo -n`), and it
    reads the unit's environment back after writing, so a step that was refused or did not
    take is reported rather than assumed.
    """

    VARIABLE = "OLLAMA_NUM_PARALLEL"
    DROP_IN = "/etc/systemd/system/ollama.service.d/vibey-parallel.conf"

    def __init__(
        self,
        client: OllamaClientInterface,
        *,
        unit: str = "ollama.service",
        run: Slots.Runner | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        timeout_s: float = 120.0,
    ) -> None:
        self._client = client
        self._unit = unit
        self._run = run or Slots._run
        self._sleep = sleep
        self._clock = clock
        self._timeout_s = timeout_s

    @staticmethod
    def drop_in(parallel: int) -> str:
        return f"[Service]\nEnvironment=OLLAMA_NUM_PARALLEL={parallel}\n"

    def current(self) -> int | None:
        raw = self._run(["systemctl", "show", self._unit, "--property=Environment", "--value"])
        for assignment in raw.split():
            name, _, value = assignment.partition("=")
            if name == self.VARIABLE and value.isdigit():
                return int(value)
        return None

    def apply(self, parallel: int) -> None:
        # One is Ollama's own default; the drop-in is removed rather than pinned to it.
        wanted = parallel if parallel > 1 else None
        if wanted is None:
            self._run(["sudo", "-n", "rm", "-f", self.DROP_IN])
        else:
            with tempfile.TemporaryDirectory() as scratch:
                source = Path(scratch) / "vibey-parallel.conf"
                source.write_text(self.drop_in(wanted), encoding="utf-8")
                self._run(["sudo", "-n", "install", "-D", "-m", "644", str(source), self.DROP_IN])
        self._run(["sudo", "-n", "systemctl", "daemon-reload"])
        self._run(["sudo", "-n", "systemctl", "restart", self._unit])
        found = self.current()
        if found != wanted:
            raise RuntimeError(
                f"{self._unit} states {self.VARIABLE}={found}, not {wanted}: writing "
                f"{self.DROP_IN} needs passwordless sudo"
            )
        deadline = self._clock() + self._timeout_s
        while not self._client.version():
            if self._clock() >= deadline:
                raise RuntimeError(
                    f"{self._unit} did not answer at {self._client.base_url} after a restart"
                )
            self._sleep(1.0)
