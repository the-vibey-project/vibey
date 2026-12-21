# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Accepts or waives the VISUAL_DESIGN interstitial (M5 task 5.13).

`vibey visual accept` / `vibey visual waive` are the `VISUAL_DESIGN -> BUILD`
guard from phase-protocols.md: build cannot consume an incomplete or
unreviewed visual plan. The decision is ledgered as VisualDesignAccepted or
VisualDesignWaived before the phase transitions, mirroring how
DesignAcceptanceService ledgers the DESIGN choice gate.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.services.build_kickoff import BuildKickoff
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.design_ledger_interface import (
    DesignLedgerInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.application.engine.services.interfaces.visual_acceptance_service_interface import (
    VisualAcceptanceServiceInterface,
)
from vibey.application.engine.services.interfaces.visual_inventory_repository_interface import (
    VisualInventoryRepositoryInterface,
)
from vibey.application.engine.services.visual_asset_evidence import VisualAssetEvidence
from vibey.domain.engine.contracts.transition_request import TransitionRequest
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.phase_state import PhaseState
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.transition_evidence import TransitionEvidence
from vibey.domain.engine.models.visual_decision import VisualDecision
from vibey.domain.engine.services.phase_support import PhaseSupport


class VisualAcceptanceService(VisualAcceptanceServiceInterface):
    def __init__(
        self,
        *,
        projects: ProjectStoreInterface,
        ledger: DesignLedgerInterface,
        inventories: VisualInventoryRepositoryInterface,
        assets: VisualAssetEvidence,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
    ) -> None:
        self._projects = projects
        self._ledger = ledger
        self._inventories = inventories
        self._assets = assets
        self._jobs = jobs
        self._clock = clock

    async def settle(self, project_id: UUID, *, decision: VisualDecision) -> ProjectRecord:
        if decision not in (VisualDecision.ACCEPTED, VisualDecision.WAIVED):
            raise ValueError("decision must be ACCEPTED or WAIVED")
        project = await self._projects.get(project_id)
        if project is None:
            raise ValueError(f"unknown project {project_id}")
        inventory = await self._inventories.load(project_id, project.cycle)
        if inventory is None:
            raise ValueError("no visual inventory exists")
        violations = inventory.is_complete()

        state = PhaseState(project.phase, project.cycle, project.max_cycles, project.updated_at)
        evidence = TransitionEvidence(
            visual_decision=decision,
            visual_inventory_complete=not violations,
            visual_assets_unresolved=await self._assets.unresolved(project, inventory),
        )
        outcome = PhaseSupport.evaluate_transition(
            state, TransitionRequest(Phase.BUILD, "visual design settled", evidence)
        )
        if outcome != PhaseSupport.ALLOWED:
            raise ValueError("; ".join(outcome.violations))

        now = self._clock.now()
        event = VisualAcceptanceService._settle_event(decision, now)
        await self._ledger.append(project_id, project.cycle, None, None, event)
        settled = await self._projects.transition(
            project_id, expected=Phase.VISUAL_DESIGN, to=Phase.BUILD
        )
        await BuildKickoff.enqueue_build_decompose(self._jobs, settled)
        return settled

    @staticmethod
    def _settle_event(decision: VisualDecision, now: datetime) -> DesignEvent:
        kind = (
            EventKind.VISUAL_DESIGN_ACCEPTED
            if decision is VisualDecision.ACCEPTED
            else EventKind.VISUAL_DESIGN_WAIVED
        )
        return DesignEvent(kind=kind, provenance=Provenance.TRUSTED, produced_at=now, payload={})
