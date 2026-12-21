# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The claim-time look at an active engine failover (ADR-0070): probe, then hand back.

A failover ends only on a recorded probe of the exhausted engine, never on a clock
(sub-doctrine 10.f). The selecting provider calls `tick` before it chooses an engine for a
job, so a project that is failed over is looked at exactly as often as it has work -- no
timer, no thread, and nothing left running for a project nobody is working on.

One tick, in order:

1. Nothing active, or the exhausted engine is not one a probe can speak for: idle.
2. A `handback_gate_failed` gate is open: the no-loss gate already ended in HUMAN once, and
   asking again every claim would raise a gate per job. Wait for the person (never block a
   worker on one: the project simply stays on the target until the gate is answered).
3. No ok probe on record yet and the interval has not passed since the last one: not due.
4. Otherwise run ONE probe through the driver's own `ProcessPort`, judged by the same
   `ProbeVerdictReader` the driver uses, and record it for the exhausted engine.
5. With an ok probe on record, ask the service to hand back. The brief is gated like the
   failover's; a gate that ends in HUMAN is raised as a project-level `human_gate` row and
   noticed through the usual gate notices.

`tick` never raises: a probe or database that fails must not stop a job from being
selected, and the next claim looks again.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from uuid import UUID

from vibey.application.engine.contracts.engine_probe_outcome import EngineProbeOutcome
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.engine_failover_prober_interface import (
    EngineFailoverProberInterface,
)
from vibey.application.engine.services.interfaces.engine_failover_service_interface import (
    EngineFailoverServiceInterface,
)
from vibey.application.engine.services.interfaces.engine_probe_workspace_interface import (
    EngineProbeWorkspaceInterface,
)
from vibey.application.engine.services.interfaces.failover_handoff_gate_interface import (
    FailoverHandoffGateInterface,
)
from vibey.application.engine.services.interfaces.gate_notice_service_interface import (
    GateNoticeServiceInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.application.engine.services.interfaces.process_port_interface import ProcessPortInterface
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.failover_settings import FailoverSettings
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.failover import Failover
from vibey.domain.engine.services.gate_notice import GateNotice


class EngineFailoverProber(EngineFailoverProberInterface):
    """Declared by `interfaces/engine_failover_coordinator_interface.py`."""

    HANDBACK_GATE_KIND = "handback_gate_failed"

    PROBE_TIMEOUT_SECONDS = 120.0

    def __init__(
        self,
        *,
        service: EngineFailoverServiceInterface,
        settings: FailoverSettings,
        gate: FailoverHandoffGateInterface,
        gates: HumanGateRepositoryInterface,
        processes: ProcessPortInterface,
        clock: ClockInterface,
        probeable: frozenset[EngineId],
        workspace: EngineProbeWorkspaceInterface,
        notices: GateNoticeServiceInterface | None = None,
        notification_config: Mapping[str, object] | None = None,
        logger: LoggerInterface | None = None,
        probe_timeout: float = PROBE_TIMEOUT_SECONDS,
    ) -> None:
        self._service = service
        self._settings = settings
        self._gate = gate
        self._gates = gates
        self._processes = processes
        self._clock = clock
        self._probeable = probeable
        self._workspace = workspace
        self._notices = notices
        self._notification_config = notification_config
        self._logger = logger
        self._probe_timeout = probe_timeout

    async def tick(self, project_id: UUID) -> EngineProbeOutcome:
        try:
            return await self._tick(project_id)
        except Exception as exc:  # noqa: BLE001 -- see the module docstring: never raises
            if self._logger is not None:
                self._logger.warning(
                    "engine_failover.tick_failed", project_id=str(project_id), error=str(exc)
                )
            return EngineProbeOutcome("error", str(exc))

    async def _tick(self, project_id: UUID) -> EngineProbeOutcome:
        status = await self._service.status(project_id)
        if not status.active or status.failover is None:
            return EngineProbeOutcome("idle")
        exhausted = Engine.engine_id_parser().known(
            str(status.failover.payload.get("from_engine", ""))
        )
        if exhausted is None or exhausted not in self._probeable:
            return EngineProbeOutcome("idle")
        if any(
            gate.kind == EngineFailoverProber.HANDBACK_GATE_KIND
            for gate in await self._gates.open_for_project(project_id)
        ):
            return EngineProbeOutcome("gated")
        if status.probe_ok is None:
            if not status.probe_due(self._clock.now(), interval=self._settings.probe_interval):
                return EngineProbeOutcome("not_due")
            verdict_ok, detail = await self._probe()
            await self._service.record_probe(
                project_id, engine=exhausted, ok=verdict_ok, detail=detail
            )
            if not verdict_ok:
                return EngineProbeOutcome("probe_failed", detail)
        decision = await self._gate.run(
            project_id,
            lambda materials: self._service.hand_back(
                project_id,
                producer=materials.producer,
                ref=materials.ref,
                budget=materials.budget,
            ),
        )
        if decision.result == "handed_back":
            return EngineProbeOutcome("handed_back", f"{exhausted.value} is selectable again")
        if decision.result == "parked":
            await self._park(project_id, exhausted)
            return EngineProbeOutcome("parked")
        # Another worker handed back between this one's read and its own: nothing to do.
        return EngineProbeOutcome("idle", decision.result)

    async def _park(self, project_id: UUID, exhausted: EngineId) -> None:
        gate = await self._gates.raise_gate(
            project_id,
            None,
            HumanGateRequest(
                kind=EngineFailoverProber.HANDBACK_GATE_KIND,
                prompt=(
                    f"{exhausted.value} answered its probe, but the no-loss gate failed even in "
                    f"full-transcript mode, so the project is still on "
                    f"{self._settings.target_engine}. How should the handback proceed?"
                ),
            ),
        )
        if self._notices is None:
            return
        try:
            await self._notices.deliver(
                gate, notice=GateNotice.RAISED_NOTICE, config=self._notification_config
            )
        except Exception as exc:  # noqa: BLE001 -- the gate row is the record; the notice is best effort
            if self._logger is not None:
                self._logger.warning(
                    "engine_failover.notice_failed", gate_id=str(gate.gate_id), error=str(exc)
                )

    async def _probe(self) -> tuple[bool, str]:
        try:
            # Made ready before EVERY probe: a planted `.claude/settings.json` or hook in the
            # directory a `claude -p` runs in would be code the worker executes. A directory
            # that cannot be made safe is a probe that does not run, never one that runs anyway.
            cwd = await asyncio.to_thread(self._workspace.prepare)
            outcome = await asyncio.to_thread(
                self._processes.run,
                self._settings.probe_argv,
                cwd=cwd,
                timeout=self._probe_timeout,
            )
        except Exception as exc:  # noqa: BLE001 -- a probe that cannot run is a failed probe
            return False, f"the probe could not run: {exc}"
        verdict = Failover.probe_verdicts().read(outcome.exit_code, outcome.stdout)
        return verdict.ok, verdict.detail
