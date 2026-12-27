# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import unicodedata
from collections.abc import Sequence
from typing import ClassVar
from uuid import UUID

from vibey.domain.engine.contracts.transition_request import TransitionRequest
from vibey.domain.engine.models.abandonment_refused import AbandonmentRefused
from vibey.domain.engine.models.abandonment_verdict import AbandonmentVerdict
from vibey.domain.engine.models.denied import Denied
from vibey.domain.engine.models.invalid_abandonment import InvalidAbandonment
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.phase_state import PhaseState
from vibey.domain.engine.models.transition_evidence import TransitionEvidence
from vibey.domain.engine.services.abandonment import Abandonment
from vibey.domain.engine.services.interfaces.abandonment_policy_interface import (
    AbandonmentPolicyInterface,
)
from vibey.domain.engine.services.interfaces.actor_label_policy_interface import (
    ActorLabelPolicyInterface,
)
from vibey.domain.engine.services.phase_support import PhaseSupport


class AbandonmentPolicy(AbandonmentPolicyInterface):
    """Declared by `interfaces/abandonment_interface.py::AbandonmentPolicyInterface`."""

    MAX_REASON_LENGTH: ClassVar[int] = 2000
    """Room for a sentence or two of why; short enough to print."""

    def __init__(
        self,
        *,
        actors: ActorLabelPolicyInterface = Abandonment.ABANDONMENT_ACTORS,
    ) -> None:
        self._actors = actors

    @property
    def guard(self) -> str:
        return Abandonment.GUARD

    @property
    def unsettled_states(self) -> frozenset[str]:
        return frozenset(state.value for state in Abandonment.UNSETTLED_JOB_STATES)

    def reason(self, text: str) -> str:
        reason = text.strip()
        if not reason:
            raise InvalidAbandonment("the reason for abandoning a project cannot be empty")
        if len(reason) > self.MAX_REASON_LENGTH:
            raise InvalidAbandonment(
                f"the reason for abandoning a project is over {self.MAX_REASON_LENGTH} characters"
            )
        if any(unicodedata.category(char).startswith("C") for char in reason):
            raise InvalidAbandonment(
                "the reason for abandoning a project cannot contain control or formatting "
                "characters"
            )
        return reason

    def actor(self, label: str | None, *, account: str) -> str:
        return self._actors.resolve(label, account=account)

    def decide(self, state: PhaseState) -> AbandonmentVerdict:
        if state.phase is Phase.ABANDONED:
            return AbandonmentVerdict.ALREADY_ABANDONED
        if state.phase is Phase.DONE:
            raise AbandonmentRefused(
                "the project is done: it finished, which is a different ending from "
                "abandoned, so it is left as it is"
            )
        outcome = PhaseSupport.evaluate_transition(
            state, TransitionRequest(Phase.ABANDONED, Abandonment.GUARD, TransitionEvidence())
        )
        if isinstance(outcome, Denied):
            raise AbandonmentRefused(
                f"the project cannot be abandoned from phase {state.phase.value!r}: "
                + "; ".join(outcome.violations)
            )
        return AbandonmentVerdict.ABANDON

    def transition_attribution(
        self,
        *,
        reason: str,
        by: str,
        account: str,
        cancelled_jobs: Sequence[UUID],
        withdrawn_gates: Sequence[UUID],
    ) -> dict[str, object]:
        return {
            "reason": reason,
            "by": by,
            "account": account,
            "cancelled_jobs": [str(job_id) for job_id in cancelled_jobs],
            "withdrawn_gates": [str(gate_id) for gate_id in withdrawn_gates],
        }

    def withdrawn_answer(self) -> dict[str, object]:
        return {"withdrawn": True, "reason": Abandonment.WITHDRAWN_REASON}

    def request_id(self, project_id: UUID) -> str:
        return f"abandon:{project_id}"

    def withdrawal_payload(
        self,
        *,
        gate_id: UUID,
        gate_kind: str,
        job_id: UUID | None,
        request_id: str,
        by: str,
        account: str,
    ) -> dict[str, object]:
        return {
            "gate_id": str(gate_id),
            "gate_kind": gate_kind,
            "job_id": str(job_id) if job_id is not None else None,
            "request_id": request_id,
            "reason": Abandonment.WITHDRAWN_REASON,
            "by": by,
            "account": account,
        }
