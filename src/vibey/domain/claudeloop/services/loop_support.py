# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from datetime import datetime

from vibey.domain.claudeloop.models.authentication_failed import AuthenticationFailed
from vibey.domain.claudeloop.models.available import Available
from vibey.domain.claudeloop.models.blocked import Blocked
from vibey.domain.claudeloop.models.continue_model import ContinueModel
from vibey.domain.claudeloop.models.credits_exhausted import CreditsExhausted
from vibey.domain.claudeloop.models.delay_then_send import DelayThenSend
from vibey.domain.claudeloop.models.done import Done
from vibey.domain.claudeloop.models.finish import Finish
from vibey.domain.claudeloop.models.phase import Phase
from vibey.domain.claudeloop.models.progress_wait_config import ProgressWaitConfig
from vibey.domain.claudeloop.models.run_probe import RunProbe
from vibey.domain.claudeloop.models.run_state import RunState
from vibey.domain.claudeloop.models.schedule_probe import ScheduleProbe
from vibey.domain.claudeloop.models.send_turn import SendTurn
from vibey.domain.claudeloop.models.wait_policy_config import WaitPolicyConfig
from vibey.domain.claudeloop.models.wind_down import WindDown
from vibey.domain.claudeloop.models.wind_down_and_finish import WindDownAndFinish
from vibey.domain.claudeloop.models.window_exhausted import WindowExhausted
from vibey.domain.claudeloop.services.backend_misconfigured import BackendMisconfigured
from vibey.domain.claudeloop.services.budget_ledger import BudgetLedger
from vibey.domain.claudeloop.services.capacity_support import CapacitySupport
from vibey.domain.claudeloop.services.completion_support import CompletionSupport
from vibey.domain.claudeloop.services.interfaces.loop_support_interface import LoopSupportInterface
from vibey.domain.claudeloop.services.waiting import Waiting


class LoopSupport(LoopSupportInterface):
    """The autonomous run loop's pure state machine.

    `application.runner.AutonomousRunner` executes the Decisions this module produces
    against real ports (agent gateway, clock, sleeper, ...). Nothing in this module
    performs I/O; every transition is a function of (RunState, an event, now).
    """

    Decision = SendTurn | RunProbe | ScheduleProbe | DelayThenSend | WindDownAndFinish | Finish

    @staticmethod
    def decide_progress_delay(
        *,
        verdict: ContinueModel,
        tree_changed: bool,
        now: datetime,
        streak: int,
        config: ProgressWaitConfig = Waiting.default_progress_wait_config(),
    ) -> DelayThenSend | None:
        """When remaining_work is wait-only and the tree did not change, back off."""
        if tree_changed or not Waiting.is_wait_only_remaining_work(verdict.remaining_work):
            return None
        return DelayThenSend(
            at=Waiting.next_progress_wait_instant(now=now, streak=streak, config=config)
        )

    @staticmethod
    def start(ledger: BudgetLedger) -> RunState:
        return RunState(phase=Phase.PREFLIGHT, ledger=ledger)

    @staticmethod
    def decide_preflight(
        state: RunState,
        capacity: CapacitySupport.CapacityState,
        *,
        now: datetime,
        config: WaitPolicyConfig = Waiting.default_wait_policy_config(),
    ) -> tuple[RunState, LoopSupport.Decision]:
        """The very first thing a run does: check whether we're already mid-cooldown
        before spending a real attempt (mirrors preflight_wait() in the legacy script)."""
        terminal = LoopSupport._terminal(state, capacity)
        if terminal is not None:
            return terminal
        if isinstance(capacity, Available):
            return RunState(phase=Phase.RUNNING, ledger=state.ledger), SendTurn()
        return LoopSupport._enter_waiting(state, capacity, now=now, config=config)

    @staticmethod
    def decide_after_turn(
        state: RunState,
        *,
        capacity: CapacitySupport.CapacityState,
        verdict: CompletionSupport.CompletionVerdict,
        now: datetime,
        config: WaitPolicyConfig = Waiting.default_wait_policy_config(),
        dollars: float = 0.0,
        wind_down: WindDown | None = None,
    ) -> tuple[RunState, LoopSupport.Decision]:
        """Called once a real turn has completed. A capacity rejection always outranks a
        completion claim — a limit message truncating mid-response could coincidentally
        contain marker-like text, but hitting a real limit is never "done".

        The precedence below is the whole safety argument for ``wind_down``, and it
        is guaranteed by placement rather than by a comment:

          1. authentication failure    terminal, waiting cannot fix credentials
             or backend misconfigured  terminal, waiting cannot pull a model either
          2. any real capacity block   a *real* rejection always beats a predicted one
          3. Done                      never turn a completed run into a handoff
          4. Blocked                   a blocked run has nothing to hand over
          5. hard budget cap           an exact cap beats an estimate
          6. wind_down                 <- the only new branch
          7. SendTurn

        So only Continue + Available + not-exhausted can wind down: one reachable
        branch in an otherwise untouched state machine.
        """
        new_ledger = state.ledger.spend_turn(dollars=dollars)

        terminal = LoopSupport._terminal(state, capacity)
        if terminal is not None:
            return terminal

        if not isinstance(capacity, Available):
            return LoopSupport._enter_waiting(
                RunState(phase=state.phase, ledger=new_ledger), capacity, now=now, config=config
            )

        if isinstance(verdict, Done):
            return (
                RunState(phase=Phase.COMPLETE, ledger=new_ledger),
                Finish(success=True, reason=verdict.summary),
            )
        if isinstance(verdict, Blocked):
            return (
                RunState(phase=Phase.FAILED, ledger=new_ledger, failure_reason=verdict.reason),
                Finish(success=False, reason=verdict.reason),
            )
        # Precondition, not a security gate: CompletionVerdict is the closed union
        # {Done, Blocked, Continue} and both other members are handled above, so this
        # is exhaustive by construction — asserted here to fail loudly if a future
        # variant is added to the union without a matching branch here.
        assert isinstance(verdict, ContinueModel)  # nosec B101

        running = RunState(phase=Phase.RUNNING, ledger=new_ledger)
        if new_ledger.any_exhausted:
            return LoopSupport._fail(running, "budget exhausted"), Finish(
                success=False, reason="budget exhausted"
            )
        if wind_down is not None:
            return (
                RunState(phase=Phase.HANDOFF, ledger=new_ledger),
                WindDownAndFinish(reason=wind_down.reason, forecast=wind_down.forecast),
            )
        return running, SendTurn()

    @staticmethod
    def decide_after_probe(
        state: RunState,
        capacity: CapacitySupport.CapacityState,
        *,
        now: datetime,
        config: WaitPolicyConfig = Waiting.default_wait_policy_config(),
    ) -> tuple[RunState, LoopSupport.Decision]:
        """Called once a throwaway probe turn has completed while waiting."""
        terminal = LoopSupport._terminal(state, capacity)
        if terminal is not None:
            return terminal
        if isinstance(capacity, Available):
            return RunState(phase=Phase.RUNNING, ledger=state.ledger), SendTurn()
        return LoopSupport._enter_waiting(state, capacity, now=now, config=config, is_reprobe=True)

    @staticmethod
    def _enter_waiting(
        state: RunState,
        capacity: CapacitySupport.CapacityState,
        *,
        now: datetime,
        config: WaitPolicyConfig = Waiting.default_wait_policy_config(),
        is_reprobe: bool = False,
    ) -> tuple[RunState, LoopSupport.Decision]:
        # Precondition, not a security gate: every caller (decide_preflight,
        # decide_after_turn, decide_after_probe) only reaches _enter_waiting after
        # excluding Available and the terminal states (_terminal), so this is
        # exhaustive by construction — asserted here to fail loudly if a future
        # caller breaks that.
        assert isinstance(capacity, (WindowExhausted, CreditsExhausted))  # nosec B101
        started = state.started_waiting_at if is_reprobe and state.started_waiting_at else now
        probe_count = state.probe_count + 1 if is_reprobe else 0

        if Waiting.wait_exceeded(started_waiting_at=started, now=now, config=config):
            failed = RunState(
                phase=Phase.FAILED,
                ledger=state.ledger,
                started_waiting_at=started,
                probe_count=probe_count,
                failure_reason="max wait exceeded",
            )
            return failed, Finish(success=False, reason="max wait exceeded")

        at = Waiting.next_probe_instant(
            capacity, now=now, started_waiting_at=started, probe_count=probe_count, config=config
        )
        waiting = RunState(
            phase=Phase.WAITING,
            ledger=state.ledger,
            started_waiting_at=started,
            probe_count=probe_count,
        )
        return waiting, ScheduleProbe(at=at)

    @staticmethod
    def _terminal(
        state: RunState, capacity: CapacitySupport.CapacityState
    ) -> tuple[RunState, LoopSupport.Decision] | None:
        """The Finish for a capacity state no wait can fix, or None to carry on.

        Shared by all three decide_* functions so the terminal set is written once:
        authentication failure and backend misconfiguration both end the run, and
        both need a human before it can succeed.
        """
        if isinstance(capacity, AuthenticationFailed):
            reason = "authentication failed"
        elif isinstance(capacity, BackendMisconfigured):
            reason = capacity.describe()
        else:
            return None
        return LoopSupport._fail(state, reason), Finish(success=False, reason=reason)

    @staticmethod
    def _fail(state: RunState, reason: str) -> RunState:
        return RunState(phase=Phase.FAILED, ledger=state.ledger, failure_reason=reason)
