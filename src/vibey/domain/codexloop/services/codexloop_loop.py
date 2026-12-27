# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from vibey.domain.codexloop.models.auth_failed import AuthFailed
from vibey.domain.codexloop.models.available import Available
from vibey.domain.codexloop.models.backoff_until import BackoffUntil
from vibey.domain.codexloop.models.blocked import Blocked
from vibey.domain.codexloop.models.continue_model import ContinueModel
from vibey.domain.codexloop.models.done import Done
from vibey.domain.codexloop.models.drain import Drain
from vibey.domain.codexloop.models.finish import Finish
from vibey.domain.codexloop.models.loop_outcome import LoopOutcome
from vibey.domain.codexloop.models.probe import Probe
from vibey.domain.codexloop.models.quota_exhausted import QuotaExhausted
from vibey.domain.codexloop.models.run_state import RunState
from vibey.domain.codexloop.models.send_turn import SendTurn
from vibey.domain.codexloop.models.stop import Stop
from vibey.domain.codexloop.models.throttle_exhausted import ThrottleExhausted
from vibey.domain.codexloop.models.transient_backend_error import TransientBackendError
from vibey.domain.codexloop.models.wait_until import WaitUntil
from vibey.domain.codexloop.models.wind_down_and_finish import WindDownAndFinish
from vibey.domain.codexloop.models.window_exhausted import WindowExhausted
from vibey.domain.codexloop.services.budget_ledger import BudgetLedger
from vibey.domain.codexloop.services.control_support import ControlSupport
from vibey.domain.codexloop.services.interfaces.codexloop_loop_interface import (
    CodexloopLoopInterface,
)


class CodexloopLoop(CodexloopLoopInterface):
    """Pure run-loop state machine: (RunState, LoopOutcome, now) -> Decision."""

    Decision = SendTurn | Probe | WaitUntil | BackoffUntil | Finish | Drain | WindDownAndFinish

    _TERMINAL = frozenset({RunState.Complete, RunState.Failed, RunState.Handoff})

    _DEADLINE_STATES = frozenset(
        {
            RunState.Preflight,
            RunState.Waiting,
            RunState.Probing,
            RunState.ThrottleBackoff,
        }
    )

    _WAKE_STATES = frozenset({RunState.Waiting, RunState.ThrottleBackoff})

    _TURN_STATES = frozenset({RunState.Running, RunState.Evaluating})

    @staticmethod
    def _stay_terminal(state: RunState) -> tuple[RunState, CodexloopLoop.Decision]:
        if state is RunState.Complete:
            return RunState.Complete, Finish(success=True, reason="done")
        if state is RunState.Handoff:
            # Reported as a failure of *this* run, which is accurate: it did not
            # finish the work. The marker on disk is what says it can be resumed.
            return RunState.Handoff, Finish(success=False, reason="handoff")
        return RunState.Failed, Finish(success=False, reason="failed")

    @staticmethod
    def _has_stop(controls: Sequence[ControlSupport.ControlCommand]) -> bool:
        return any(isinstance(command, Stop) for command in controls)

    @staticmethod
    def _route_capacity(
        state: RunState,
        outcome: LoopOutcome,
        now: datetime,
        ledger: BudgetLedger,
    ) -> tuple[RunState, CodexloopLoop.Decision]:
        capacity = outcome.capacity
        if isinstance(capacity, AuthFailed):
            return RunState.Failed, Finish(success=False, reason="auth")

        if state in CodexloopLoop._WAKE_STATES:
            return RunState.Probing, Probe()

        if isinstance(capacity, ThrottleExhausted):
            return RunState.ThrottleBackoff, BackoffUntil(until=now)

        if isinstance(capacity, (WindowExhausted, QuotaExhausted, TransientBackendError)):
            return RunState.Waiting, WaitUntil(until=now)

        if isinstance(capacity, Available):
            return CodexloopLoop._route_available(state, outcome, ledger)

        # Closed-union exhaustiveness: CapacityState is a finite ADT. This assert is
        # a precondition on that union, not a security gate.
        assert False, f"unhandled capacity state: {capacity!r}"  # noqa: B011  # nosec B101  # pragma: no cover

    @staticmethod
    def _route_available(
        state: RunState,
        outcome: LoopOutcome,
        ledger: BudgetLedger,
    ) -> tuple[RunState, CodexloopLoop.Decision]:
        if state is RunState.Preflight or state is RunState.Probing:
            return CodexloopLoop._send_turn_or_budget(ledger)
        if state in CodexloopLoop._TURN_STATES:
            return CodexloopLoop._evaluate_completion(outcome, ledger)
        # Closed-union exhaustiveness: remaining RunState values are a finite ADT.
        # This assert is a precondition on that union, not a security gate.
        assert False, f"unhandled run state: {state!r}"  # noqa: B011  # nosec B101  # pragma: no cover

    @staticmethod
    def _send_turn_or_budget(ledger: BudgetLedger) -> tuple[RunState, CodexloopLoop.Decision]:
        exceeded = ledger.exceeded()
        if exceeded is not None:
            return RunState.Failed, Finish(success=False, reason=exceeded)
        return RunState.Running, SendTurn()

    @staticmethod
    def _evaluate_completion(
        outcome: LoopOutcome, ledger: BudgetLedger
    ) -> tuple[RunState, CodexloopLoop.Decision]:
        completion = outcome.completion
        if isinstance(completion, Done):
            return RunState.Complete, Finish(success=True, reason="done")
        if isinstance(completion, Blocked):
            return RunState.Failed, Finish(success=False, reason=completion.reason)
        exceeded = ledger.exceeded()
        if exceeded is not None:
            return RunState.Failed, Finish(success=False, reason=exceeded)
        # Placement is the safety argument: Done, Blocked and an exact budget cap
        # all outrank a *predicted* stop, and a real capacity rejection never
        # reaches here at all -- _route_capacity handles those first.
        if outcome.wind_down is not None:
            return RunState.Handoff, WindDownAndFinish(
                reason=outcome.wind_down.reason, forecast=outcome.wind_down.forecast
            )
        if isinstance(completion, ContinueModel):
            return RunState.Running, SendTurn()
        if completion is None:
            return RunState.Evaluating, Probe()
        # Closed-union exhaustiveness: CompletionVerdict | None is a finite ADT.
        # This assert is a precondition on that union, not a security gate.
        assert False, f"unhandled completion verdict: {completion!r}"  # noqa: B011  # nosec B101  # pragma: no cover
