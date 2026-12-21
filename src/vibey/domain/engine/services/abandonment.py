# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.models.invalid_abandonment import InvalidAbandonment
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.services.actor_label_policy import ActorLabelPolicy
from vibey.domain.engine.services.interfaces.abandonment_interface import AbandonmentInterface
from vibey.domain.engine.services.interfaces.actor_label_policy_interface import (
    ActorLabelPolicyInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.services.abandonment_policy import AbandonmentPolicy


class Abandonment(AbandonmentInterface):
    """Abandoning a project (`vibey abandon`): the operator's clean exit.

    Abandoned is a terminal phase the machine allows from every phase short of done, intake
    included (`phase.py`), and nothing in vibey reaches it on its own -- a person decides a
    project is not going to finish. This decides whether it may, through the one guard every
    phase move takes (`evaluate_transition`), and names what the decision records:

    - **The move.** A `PhaseTransitioned` into abandoned whose `guard` is `GUARD` and whose
      payload carries the operator's `reason`, `by` and `account`, and the ids of every job
      it cancelled and every gate it withdrew -- one event, so the ledger says what stopped.
    - **The gates.** Each open gate is closed, never deleted: its row records the withdrawal
      as its answer, and a `GateWithdrawn` event records why. Nobody answered the question;
      the project it asked for no longer wants one.

    A done project is refused: it finished, which is a different ending, and nothing leads
    out of abandoned, so abandoning twice is a no-op -- the verdict says so, and nothing is
    written. A reason and a `--by` label are printed and stored as given, so each must be
    visible text: not empty, not over its length, free of control and formatting characters.

    Pure: states in, verdicts and payloads out.
    """

    GUARD: Final = "operator abandoned"

    """The rule an abandonment's `PhaseTransitioned` names: a person decided, no evidence did."""

    WITHDRAWN_REASON: Final = "project abandoned"

    """Why every gate an abandonment closes was closed."""

    UNSETTLED_JOB_STATES: Final = frozenset(
        {
            JobState.READY,
            JobState.LEASED,
            JobState.AWAITING_HUMAN,
            JobState.AWAITING_CAPACITY,
        }
    )

    """Every state a job can still leave. Succeeded, failed and cancelled jobs are settled and
stay as they are: an abandonment stops work, it does not rewrite what already happened."""

    ABANDONMENT_ACTORS: Final[ActorLabelPolicyInterface] = ActorLabelPolicy(
        subject="the name an abandonment is recorded under", error=InvalidAbandonment
    )

    """`--by`, checked as every person-made record checks it, refused in this command's words."""

    @classmethod
    @functools.cache
    def abandonment_policy(cls) -> AbandonmentPolicy:
        from vibey.domain.engine.services.abandonment_policy import AbandonmentPolicy

        return AbandonmentPolicy()

    """The policy every abandonment shares. Stateless, so one instance serves."""
