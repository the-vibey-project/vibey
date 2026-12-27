# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Deterministic WorkPlanProducer: the faked half of the two-mode harness.

Emits the walking skeleton first (no dependencies, per phase-protocols.md
2.1's "goes first, alone" rule) and one work item per acceptance criterion,
each depending only on the skeleton -- trivially topologically valid, and
every criterion maps to exactly one item, so `validate_decomposition` passes
by construction for any buildable spec. The live, model-driven producer
lands with rotation wiring; this one powers `--provider scripted` and CI.
"""

from __future__ import annotations

from vibey.application.engine.services.interfaces.checkout_view_interface import (
    CheckoutViewInterface,
)
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.verification_spec import VerificationSpec
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.infrastructure.engine.services.interfaces.scripted_work_plan_producer_interface import (
    ScriptedWorkPlanProducerInterface,
)


class ScriptedWorkPlanProducer(ScriptedWorkPlanProducerInterface):
    WALKING_SKELETON_ITEM_ID = "ws"

    async def decompose(
        self, spec: DesignSpec, *, checkout: CheckoutViewInterface | None = None
    ) -> tuple[WorkItem, ...]:
        # `checkout` is not consulted: every scripted verification is empty, so the
        # plan names no file for it to judge.
        # build.verify refuses any item whose verification checks no
        # criteria (an item that names nothing can never be verified), so
        # the skeleton checks the first criterion -- the walking skeleton
        # proves the primary path end to end.
        skeleton_checks = (spec.criteria[0].criterion_id,) if spec.criteria else ()
        items = [
            WorkItem(
                item_id=ScriptedWorkPlanProducer.WALKING_SKELETON_ITEM_ID,
                title=f"Walking skeleton: {spec.walking_skeleton}",
                acceptance_ids=(),
                depends_on=(),
                est_effort=Effort.STANDARD,
                files_touched_hint=(),
                verification=VerificationSpec(commands=(), criteria_checked=skeleton_checks),
            )
        ]
        for index, criterion in enumerate(spec.criteria, start=1):
            items.append(
                WorkItem(
                    item_id=f"item-{index:03d}",
                    title=f"Satisfy {criterion.criterion_id}: {criterion.then}",
                    acceptance_ids=(criterion.criterion_id,),
                    depends_on=(ScriptedWorkPlanProducer.WALKING_SKELETON_ITEM_ID,),
                    est_effort=Effort.LOW,
                    files_touched_hint=(),
                    verification=VerificationSpec(
                        commands=(), criteria_checked=(criterion.criterion_id,)
                    ),
                )
            )
        return tuple(items)
