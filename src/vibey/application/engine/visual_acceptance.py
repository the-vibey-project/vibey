# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Accepts or waives the VISUAL_DESIGN interstitial (M5 task 5.13).

`vibey visual accept` / `vibey visual waive` are the `VISUAL_DESIGN -> BUILD`
guard from phase-protocols.md: build cannot consume an incomplete or
unreviewed visual plan. The decision is ledgered as VisualDesignAccepted or
VisualDesignWaived before the phase transitions, mirroring how
DesignAcceptanceService ledgers the DESIGN choice gate.
"""

from datetime import datetime
from uuid import UUID

from vibey.application.engine.build_kickoff import enqueue_build_decompose
from vibey.application.engine.design import DesignEvent
from vibey.application.engine.design_handler import DesignLedger
from vibey.application.engine.dto import ProjectRecord
from vibey.application.engine.interfaces import (
    ProjectStore,
)
from vibey.application.engine.ports import Clock, JobRepository
from vibey.application.engine.visual_asset_evidence import VisualAssetEvidence
from vibey.application.engine.visual_handler import VisualInventoryRepository
from vibey.domain.engine.ledger import EventKind, Provenance
from vibey.domain.engine.phase import (
    ALLOWED,
    Phase,
    PhaseState,
    TransitionEvidence,
    TransitionRequest,
    VisualDecision,
    evaluate_transition,
)


class VisualAcceptanceService:
    def __init__(
        self,
        *,
        projects: ProjectStore,
        ledger: DesignLedger,
        inventories: VisualInventoryRepository,
        assets: VisualAssetEvidence,
        jobs: JobRepository,
        clock: Clock,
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
        outcome = evaluate_transition(
            state, TransitionRequest(Phase.BUILD, "visual design settled", evidence)
        )
        if outcome != ALLOWED:
            raise ValueError("; ".join(outcome.violations))

        now = self._clock.now()
        event = _settle_event(decision, now)
        await self._ledger.append(project_id, project.cycle, None, None, event)
        settled = await self._projects.transition(
            project_id, expected=Phase.VISUAL_DESIGN, to=Phase.BUILD
        )
        await enqueue_build_decompose(self._jobs, settled)
        return settled


def _settle_event(decision: VisualDecision, now: datetime) -> DesignEvent:
    kind = (
        EventKind.VISUAL_DESIGN_ACCEPTED
        if decision is VisualDecision.ACCEPTED
        else EventKind.VISUAL_DESIGN_WAIVED
    )
    return DesignEvent(kind=kind, provenance=Provenance.TRUSTED, produced_at=now, payload={})
