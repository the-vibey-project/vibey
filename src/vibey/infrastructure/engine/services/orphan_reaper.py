# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Removes the containers and networks a worker that was killed outright left behind.

A clean exit removes what the worker started (`EngineContainerLauncher.close`). A SIGKILL, an
OOM kill or a power cut cannot, so every run container, egress gate and egress network carries
the label `vibey-owner=<pid of the worker>`, and the next worker to start asks the daemon for
everything so labelled and removes what belongs to a process that no longer exists. A live
worker's containers are never touched: its pid answers. Containers are removed before the
networks they were on, and each removal is independent: one that fails is reported and the
rest still go.

The pid is host-scoped, which is right: the daemon this talks to runs on the same machine as the
workers using it. (A pid reused by an unrelated process leaves a leftover until that process
exits, never removes a live one.)
"""

from __future__ import annotations

import os
from collections.abc import Callable

import structlog

from vibey.infrastructure.engine.services.egress_gate_lifecycle import EgressGateLifecycle
from vibey.infrastructure.engine.services.interfaces.orphan_reaper_interface import (
    OrphanReaperInterface,
)


class OrphanReaper(OrphanReaperInterface):
    """Declared by `interfaces/container_interfaces.py::OrphanReaperInterface`."""

    logger = structlog.get_logger(__name__)

    OWNER_LABEL = "vibey-owner"

    def __init__(
        self,
        runner: EgressGateLifecycle.DockerRunner,
        *,
        runtime: str = "docker",
        alive: Callable[[int], bool] | None = None,
    ) -> None:
        self._run = runner
        self._runtime = runtime
        self._alive = alive or self._process_exists

    @staticmethod
    def _process_exists(pid: int) -> bool:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True  # another user's process: it exists
        return True

    async def reap(self) -> int:
        """Remove every orphan; return how many were removed. Never raises."""
        removed = 0
        removed += await self._remove(
            ["ps", "-a", "--filter", f"label={OrphanReaper.OWNER_LABEL}", "--format"],
            ["rm", "-f"],
            "container",
        )
        removed += await self._remove(
            ["network", "ls", "--filter", f"label={OrphanReaper.OWNER_LABEL}", "--format"],
            ["network", "rm"],
            "network",
        )
        return removed

    async def _remove(self, listing: list[str], removal: list[str], kind: str) -> int:
        template = '{{.ID}} {{.Label "' + OrphanReaper.OWNER_LABEL + '"}}'
        if kind == "network":
            template = '{{.Name}} {{.Label "' + OrphanReaper.OWNER_LABEL + '"}}'
        try:
            code, out, err = await self._run([self._runtime, *listing, template])
        except Exception as exc:  # noqa: BLE001 - housekeeping in a worker's start
            OrphanReaper.logger.warning("orphan_listing_failed", kind=kind, error=str(exc))
            return 0
        if code != 0:
            OrphanReaper.logger.warning("orphan_listing_failed", kind=kind, error=err.strip()[:200])
            return 0
        removed = 0
        for line in out.splitlines():
            ident, _, owner = line.strip().partition(" ")
            if not ident or not owner.strip().isdigit() or self._alive(int(owner)):
                continue
            try:
                code, _, err = await self._run([self._runtime, *removal, ident])
            except Exception as exc:  # noqa: BLE001
                OrphanReaper.logger.warning(
                    "orphan_removal_failed", kind=kind, name=ident, error=str(exc)
                )
                continue
            if code == 0:
                removed += 1
                OrphanReaper.logger.info("orphan_removed", kind=kind, name=ident, owner=owner)
            else:
                OrphanReaper.logger.warning(
                    "orphan_removal_failed", kind=kind, name=ident, error=err.strip()[:200]
                )
        return removed
