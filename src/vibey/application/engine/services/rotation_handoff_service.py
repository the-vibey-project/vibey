# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

from vibey.application.engine.models.handoff_decision import HandoffDecision
from vibey.application.engine.models.too_many_wind_downs import TooManyWindDowns
from vibey.application.engine.services.engine_selector import EngineSelector
from vibey.application.engine.services.interfaces.rotation_handoff_service_interface import (
    RotationHandoffServiceInterface,
)
from vibey.domain.engine.models.engine_capacity import EngineCapacity
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.handoff_brief import HandoffBrief
from vibey.domain.engine.models.job_requirement import JobRequirement


class RotationHandoffService(RotationHandoffServiceInterface):
    """Handles engine rotation on capacity rejection or wind-down."""

    MAX_WIND_DOWNS = 3

    def __init__(
        self,
        engine_selector: EngineSelector,
        *,
        allow_list: frozenset[EngineId] | None = None,
    ) -> None:
        self._selector = engine_selector
        self._allow_list = allow_list

    async def handle_wind_down(
        self,
        project_id: UUID,
        work_item_id: str,
        current_engine: EngineId,
        requirement: JobRequirement,
        wind_down_count: int,
        ledger_snapshot: dict[str, object],
        brief: HandoffBrief | None = None,
    ) -> HandoffDecision:
        """Handle wind-down (exit code 75): select next engine, build brief.

        Wind-down is NOT a failure - it means the engine exhausted its capacity
        window gracefully and is handing off to another engine. The work item
        should be marked as Success (not Failure) to avoid burning the escalation
        ladder.

        Args:
            project_id: Project UUID
            work_item_id: Work item being rotated
            current_engine: Engine that is winding down
            requirement: Job requirements (updated to exclude current engine)
            wind_down_count: How many times this item has already rotated
            ledger_snapshot: Current ledger state for building handoff brief

        Returns:
            HandoffDecision with next engine and brief

        Raises:
            TooManyWindDowns: If wind_down_count >= MAX_WIND_DOWNS
        """
        if wind_down_count >= self.MAX_WIND_DOWNS:
            raise TooManyWindDowns(
                f"Work item {work_item_id} has rotated {wind_down_count} times "
                f"(max {self.MAX_WIND_DOWNS}). Needs human attention."
            )

        # Update requirement to exclude the engine that wound down
        updated_requirement = JobRequirement(
            effort=requirement.effort,
            capabilities=requirement.capabilities,
            excluded=requirement.excluded | {current_engine},
        )

        # Select next engine
        next_engine, _ = await self._selector.select_engine(
            project_id=project_id,
            requirement=updated_requirement,
            allow_list=self._allow_list,
        )

        # The legacy dict summary; callers running the full no-loss
        # pipeline pass the gate-verified brief alongside it.
        summary = {
            "reason": "wind_down",
            "from_engine": current_engine.value,
            "to_engine": next_engine.value,
            "work_item_id": work_item_id,
            "wind_down_count": wind_down_count + 1,
            "ledger_snapshot": ledger_snapshot,
            "remaining_work": ledger_snapshot.get("remaining_work", []),
        }

        return HandoffDecision(
            next_engine=next_engine,
            reason=f"Wind-down from {current_engine.value}",
            handoff_brief=summary,
            wind_down_count=wind_down_count + 1,
            verified_brief=brief,
        )

    async def handle_capacity_rejection(
        self,
        project_id: UUID,
        current_engine: EngineId,
        capacity_state: EngineCapacity.CapacityState,
        requirement: JobRequirement,
        ledger_snapshot: dict[str, object],
    ) -> HandoffDecision:
        """Handle capacity rejection: select next engine excluding the one that failed.

        Args:
            project_id: Project UUID
            current_engine: Engine that rejected due to capacity
            capacity_state: The capacity state (for logging/metrics)
            requirement: Job requirements
            ledger_snapshot: Current ledger state for building brief

        Returns:
            HandoffDecision with next engine and brief
        """
        # Update requirement to exclude the engine that had capacity issues
        updated_requirement = JobRequirement(
            effort=requirement.effort,
            capabilities=requirement.capabilities,
            excluded=requirement.excluded | {current_engine},
        )

        # Select next engine
        next_engine, _ = await self._selector.select_engine(
            project_id=project_id,
            requirement=updated_requirement,
            allow_list=self._allow_list,
        )

        # Build handoff brief
        brief = {
            "reason": "capacity_rejection",
            "from_engine": current_engine.value,
            "to_engine": next_engine.value,
            "capacity_state": str(type(capacity_state).__name__),
            "ledger_snapshot": ledger_snapshot,
            "remaining_work": ledger_snapshot.get("remaining_work", []),
        }

        return HandoffDecision(
            next_engine=next_engine,
            reason=f"Capacity rejection from {current_engine.value}",
            handoff_brief=brief,
            wind_down_count=0,  # Capacity rejections don't count toward wind-down limit
        )
