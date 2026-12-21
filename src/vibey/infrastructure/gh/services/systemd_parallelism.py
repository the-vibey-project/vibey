# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.gh.services.interfaces.runner_parallelism_interface import (
    RunnerParallelismInterface,
)
from vibey.infrastructure.gh.services.interfaces.systemd_parallelism_interface import (
    SystemdParallelismInterface,
)


class SystemdParallelism(SystemdParallelismInterface, RunnerParallelismInterface):
    """UNTESTED -- the Linux (systemd) runner's parallelism, for Ubuntu 26.04 LTS (#1116).

    The intended mechanism is a drop-in, `/etc/systemd/system/ollama.service.d/` holding
    `Environment=OLLAMA_NUM_PARALLEL=N`, then `systemctl daemon-reload` and `systemctl
    restart ollama`. It has not been exercised on a Linux host, so it refuses rather than
    guesses: `drop_in` renders the file for an operator to review, and `current` and `apply`
    raise until a Linux host measures them.
    """

    DROP_IN = "/etc/systemd/system/ollama.service.d/vibey-parallel.conf"

    @staticmethod
    def drop_in(parallel: int) -> str:
        return f"[Service]\nEnvironment=OLLAMA_NUM_PARALLEL={parallel}\n"

    def current(self) -> int | None:
        raise NotImplementedError(
            "reading a systemd runner's parallelism is not implemented yet (#1116)"
        )

    def apply(self, parallel: int) -> None:
        raise NotImplementedError(
            f"write {self.DROP_IN} with {self.drop_in(parallel)!r}, then `systemctl"
            " daemon-reload && systemctl restart ollama` -- not yet tested on a Linux host"
            " (#1116)"
        )
