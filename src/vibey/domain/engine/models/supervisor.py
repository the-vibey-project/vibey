# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from typing import Final, Literal

type RestartPolicy = Literal["on-failure", "always"]


class Supervisor:
    """The declared supervisor: what keeps vibey's long-running processes alive (#1189).

    Two processes have to outlive the terminal that started them: `vibey worker
    --all-projects`, which serves every project's queue, and the triaged-delivery bridge
    (`scripts/triaged_delivery.py --interval N`), which resumes and publishes projects.
    Nothing supervised either, so a reboot or a crash stopped delivery until someone
    noticed. This module is the pure half: which services exist, what each one runs,
    where it logs, and how an environment file is read. Rendering them for launchd or
    systemd, and asking the service manager whether they run, is infrastructure's.

    Every service is started through `vibey supervisor exec --env-file <file> -- <argv>`,
    on both platforms, so the environment reaches it one way, read by one parser:
    launchd has no environment-file key, and giving systemd its own `EnvironmentFile=`
    would give the two platforms two dialects of the same file.

    `vibey acp` plans its own (`acp_services`, ADR-0101): the hub (`vibey serve`) and the worker,
    restarted `always` by the user's own service manager, and the local SearXNG it provisions
    (`vibey searxng serve`, ADR-0102). Their labels reach a service manager's argv, so the label
    prefix is held to a closed alphabet here. The SearXNG unit runs the launcher directly, never
    through `supervisor exec --env-file`: that file holds the database URL, and the container gets no
    secret but its own.
    """

    """When the service manager restarts a unit: after a failed exit, or after any exit."""

    HUB: Final = "hub"

    WORKER: Final = "worker"

    SEARXNG: Final = "searxng"

    SOVEREIGNLOOP: Final = "sovereignloop"

    PAIDLOOP: Final = "paidloop"

    DELIVERY: Final = "delivery"

    DELIVERY_SCRIPT: Final = "scripts/triaged_delivery.py"

    STATE_SYNC: Final = "state-sync"

    _NAME: Final = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

    LABEL: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")

    LOOPS: Final = (SOVEREIGNLOOP, PAIDLOOP)

    _ACP_NAMES: Final = (HUB, WORKER, SEARXNG, *LOOPS)
