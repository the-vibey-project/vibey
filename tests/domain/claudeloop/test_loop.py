# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from datetime import UTC, datetime, timedelta

from vibey.domain.claudeloop.models.authentication_failed import AuthenticationFailed
from vibey.domain.claudeloop.models.available import Available
from vibey.domain.claudeloop.models.blocked import Blocked
from vibey.domain.claudeloop.models.budget import Budget
from vibey.domain.claudeloop.models.continue_model import ContinueModel
from vibey.domain.claudeloop.models.credits_exhausted import CreditsExhausted
from vibey.domain.claudeloop.models.done import Done
from vibey.domain.claudeloop.models.finish import Finish
from vibey.domain.claudeloop.models.phase import Phase
from vibey.domain.claudeloop.models.run_state import RunState
from vibey.domain.claudeloop.models.schedule_probe import ScheduleProbe
from vibey.domain.claudeloop.models.send_turn import SendTurn
from vibey.domain.claudeloop.models.wait_policy_config import WaitPolicyConfig
from vibey.domain.claudeloop.models.window_exhausted import WindowExhausted
from vibey.domain.claudeloop.services.backend_misconfigured import BackendMisconfigured
from vibey.domain.claudeloop.services.budget_ledger import BudgetLedger
from vibey.domain.claudeloop.services.loop_support import LoopSupport

NOW = datetime(2026, 8, 9, 12, 0, tzinfo=UTC)
_DEFAULT_BUDGET = Budget()


def fresh_state(budget: Budget = _DEFAULT_BUDGET) -> RunState:
    return LoopSupport.start(BudgetLedger(budget=budget))


def test_start_phase_is_preflight():
    state = fresh_state()
    assert state.phase == Phase.PREFLIGHT
    assert state.ledger.turns_spent == 0


# --- preflight ---


def test_preflight_available_transitions_to_running_and_sends_turn():
    state, decision = LoopSupport.decide_preflight(fresh_state(), Available(), now=NOW)
    assert state.phase == Phase.RUNNING
    assert isinstance(decision, SendTurn)


def test_preflight_authentication_failed_is_terminal():
    state, decision = LoopSupport.decide_preflight(
        fresh_state(), AuthenticationFailed(detail="bad"), now=NOW
    )
    assert state.phase == Phase.FAILED
    assert isinstance(decision, Finish)
    assert decision.success is False


def test_preflight_window_exhausted_enters_waiting():
    state, decision = LoopSupport.decide_preflight(
        fresh_state(), WindowExhausted(rate_limit_type="five_hour", resets_at=NOW), now=NOW
    )
    assert state.phase == Phase.WAITING
    assert isinstance(decision, ScheduleProbe)


def test_preflight_credits_exhausted_enters_waiting():
    state, decision = LoopSupport.decide_preflight(fresh_state(), CreditsExhausted(), now=NOW)
    assert state.phase == Phase.WAITING
    assert isinstance(decision, ScheduleProbe)


# --- after a real turn ---


def test_after_turn_done_verdict_completes():
    state = fresh_state()
    state = LoopSupport.start(state.ledger)
    state, decision = LoopSupport.decide_after_turn(
        state, capacity=Available(), verdict=Done(summary="finished"), now=NOW
    )
    assert state.phase == Phase.COMPLETE
    assert decision == Finish(success=True, reason="finished")
    assert state.ledger.turns_spent == 1


def test_after_turn_blocked_verdict_fails():
    state, decision = LoopSupport.decide_after_turn(
        fresh_state(), capacity=Available(), verdict=Blocked(reason="need MCP auth"), now=NOW
    )
    assert state.phase == Phase.FAILED
    assert state.failure_reason == "need MCP auth"
    assert decision == Finish(success=False, reason="need MCP auth")


def test_after_turn_continue_verdict_sends_another_turn():
    state, decision = LoopSupport.decide_after_turn(
        fresh_state(), capacity=Available(), verdict=ContinueModel(remaining_work=("x",)), now=NOW
    )
    assert state.phase == Phase.RUNNING
    assert isinstance(decision, SendTurn)


def test_after_turn_limit_outranks_completion_claim():
    """A truncated limit message could coincidentally contain marker-like text —
    hitting a real limit must always win over a Done verdict."""
    state, decision = LoopSupport.decide_after_turn(
        fresh_state(),
        capacity=WindowExhausted(rate_limit_type="five_hour", resets_at=NOW),
        verdict=Done(summary="looks done but actually limited"),
        now=NOW,
    )
    assert state.phase == Phase.WAITING
    assert isinstance(decision, ScheduleProbe)


def test_after_turn_authentication_failed_is_terminal_even_with_done_verdict():
    state, decision = LoopSupport.decide_after_turn(
        fresh_state(), capacity=AuthenticationFailed(detail="bad"), verdict=Done(), now=NOW
    )
    assert state.phase == Phase.FAILED
    assert decision.success is False


def test_after_turn_continue_but_budget_exhausted_fails():
    state = LoopSupport.start(BudgetLedger(budget=Budget(max_turns=1)))
    state, decision = LoopSupport.decide_after_turn(
        state, capacity=Available(), verdict=ContinueModel(), now=NOW
    )
    assert state.phase == Phase.FAILED
    assert decision == Finish(success=False, reason="budget exhausted")


def test_after_turn_continue_under_budget_keeps_running():
    state = LoopSupport.start(BudgetLedger(budget=Budget(max_turns=5)))
    state, decision = LoopSupport.decide_after_turn(
        state, capacity=Available(), verdict=ContinueModel(), now=NOW
    )
    assert state.phase == Phase.RUNNING
    assert isinstance(decision, SendTurn)


# --- probing while waiting ---


def test_after_probe_available_resumes_running():
    state, decision = LoopSupport.decide_after_probe(fresh_state(), Available(), now=NOW)
    assert state.phase == Phase.RUNNING
    assert isinstance(decision, SendTurn)


def test_after_probe_still_exhausted_reschedules():
    state, decision = LoopSupport.decide_after_probe(fresh_state(), CreditsExhausted(), now=NOW)
    assert state.phase == Phase.WAITING
    assert isinstance(decision, ScheduleProbe)


def test_after_probe_authentication_failed_terminal():
    state, decision = LoopSupport.decide_after_probe(
        fresh_state(), AuthenticationFailed(detail="x"), now=NOW
    )
    assert state.phase == Phase.FAILED


# --- credit top-up mid-wait: the scenario the plan calls out explicitly ---


def test_credit_topup_sequence_resumes_after_several_failed_probes():
    """Five CreditsExhausted probes, then Available on the sixth — the runner must
    resume rather than continue waiting or give up."""
    state, decision = LoopSupport.decide_preflight(fresh_state(), CreditsExhausted(), now=NOW)
    assert state.phase == Phase.WAITING
    t = NOW
    for i in range(4):
        t = t + timedelta(minutes=5 * (i + 1))
        state, decision = LoopSupport.decide_after_probe(state, CreditsExhausted(), now=t)
        assert state.phase == Phase.WAITING
        assert isinstance(decision, ScheduleProbe)
    t = t + timedelta(minutes=30)
    state, decision = LoopSupport.decide_after_probe(state, Available(), now=t)
    assert state.phase == Phase.RUNNING
    assert isinstance(decision, SendTurn)


def test_max_wait_exceeded_gives_up_rather_than_waiting_forever():
    config = WaitPolicyConfig(
        max_wait=timedelta(minutes=10), credits_probe_interval=timedelta(minutes=1)
    )
    state, decision = LoopSupport.decide_preflight(fresh_state(), CreditsExhausted(), now=NOW)
    state, decision = LoopSupport.decide_after_probe(
        state, CreditsExhausted(), now=NOW + timedelta(hours=1), config=config
    )
    assert state.phase == Phase.FAILED
    assert decision == Finish(success=False, reason="max wait exceeded")


# --- backend misconfiguration is terminal at every decision point ---

_MISCONFIGURED = BackendMisconfigured(reason="unreachable", detail="Connection refused")
_REASON = "backend misconfigured (unreachable): Connection refused"


def test_preflight_backend_misconfigured_is_terminal():
    state, decision = LoopSupport.decide_preflight(fresh_state(), _MISCONFIGURED, now=NOW)
    assert state.phase == Phase.FAILED
    assert state.failure_reason == _REASON
    assert decision == Finish(success=False, reason=_REASON)


def test_after_turn_backend_misconfigured_is_terminal_even_with_done_verdict():
    """Like authentication: a turn that could not reach its model did not finish
    anything, whatever its text says."""
    state, decision = LoopSupport.decide_after_turn(
        fresh_state(), capacity=_MISCONFIGURED, verdict=Done(), now=NOW
    )
    assert state.phase == Phase.FAILED
    assert decision == Finish(success=False, reason=_REASON)


def test_after_probe_backend_misconfigured_is_terminal_not_rescheduled():
    state, decision = LoopSupport.decide_after_probe(fresh_state(), _MISCONFIGURED, now=NOW)
    assert state.phase == Phase.FAILED
    assert decision == Finish(success=False, reason=_REASON)


def test_local_queue_full_waits_like_any_other_window():
    state, decision = LoopSupport.decide_after_turn(
        fresh_state(),
        capacity=WindowExhausted(rate_limit_type="local"),
        verdict=ContinueModel(),
        now=NOW,
    )
    assert state.phase == Phase.WAITING
    assert isinstance(decision, ScheduleProbe)
