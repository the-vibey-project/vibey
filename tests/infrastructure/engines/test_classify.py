# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import pytest

from vibey.domain.engine.models.authentication_failed import AuthenticationFailed
from vibey.domain.engine.models.available import Available
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.window_exhausted import WindowExhausted
from vibey.infrastructure.engine.services.classify_support import ClassifySupport


@pytest.mark.parametrize("engine_id", list(EngineId))
def test_credits_fixture_classifies_as_credits_exhausted(engine_id: EngineId) -> None:
    result = ClassifySupport.classify_capacity(
        engine_id, ClassifySupport.CREDITS_FIXTURES[engine_id]
    )
    assert isinstance(result, CreditsExhausted)


@pytest.mark.parametrize("engine_id", list(EngineId))
def test_window_fixture_classifies_as_window_exhausted(engine_id: EngineId) -> None:
    result = ClassifySupport.classify_capacity(
        engine_id, ClassifySupport.WINDOW_FIXTURES[engine_id]
    )
    assert isinstance(result, WindowExhausted)


@pytest.mark.parametrize("engine_id", list(EngineId))
def test_auth_fixture_classifies_as_authentication_failed(engine_id: EngineId) -> None:
    result = ClassifySupport.classify_capacity(engine_id, ClassifySupport.AUTH_FIXTURES[engine_id])
    assert isinstance(result, AuthenticationFailed)


@pytest.mark.parametrize("engine_id", list(EngineId))
def test_available_fixture_classifies_as_available(engine_id: EngineId) -> None:
    result = ClassifySupport.classify_capacity(
        engine_id, ClassifySupport.AVAILABLE_FIXTURES[engine_id]
    )
    assert isinstance(result, Available)


@pytest.mark.parametrize("engine_id", list(EngineId))
def test_credits_never_carries_a_resets_at(engine_id: EngineId) -> None:
    result = ClassifySupport.classify_capacity(
        engine_id, ClassifySupport.CREDITS_FIXTURES[engine_id]
    )
    assert not hasattr(result, "resets_at")


@pytest.mark.parametrize("engine_id", list(EngineId))
def test_credits_and_window_are_never_confused(engine_id: EngineId) -> None:
    credits_result = ClassifySupport.classify_capacity(
        engine_id, ClassifySupport.CREDITS_FIXTURES[engine_id]
    )
    window_result = ClassifySupport.classify_capacity(
        engine_id, ClassifySupport.WINDOW_FIXTURES[engine_id]
    )

    assert not isinstance(credits_result, WindowExhausted)
    assert not isinstance(window_result, CreditsExhausted)


# --- FailureClass attribution fixture corpus --------------------------------

PYTEST_FAILURE_TAIL = """
======= FAILURES =======
______ test_outbox_relay_retries ______
    assert relay.attempts == 3
AssertionError: assert 1 == 3
FAILED tests/test_relay.py::test_outbox_relay_retries - AssertionError
"""

ENGINE_CRASH_TAIL = """
Traceback (most recent call last):
  File "runner.py", line 42, in main
    raise RuntimeError("runner crashed")
RuntimeError: runner crashed
"""

VIBEY_BUG_TAIL = "VibeyInternalError: unexpected None in handoff.produce"


def test_failing_pytest_never_opens_the_circuit() -> None:
    """The single property called out by the milestone: a project test
    failure must classify WORK, never ENGINE, regardless of exit code."""
    result = ClassifySupport.attribute_failure(1, PYTEST_FAILURE_TAIL)
    assert result is FailureClass.WORK


def test_failing_pytest_is_work_even_with_a_nonstandard_exit_code() -> None:
    result = ClassifySupport.attribute_failure(2, PYTEST_FAILURE_TAIL)
    assert result is FailureClass.WORK


def test_work_marker_wins_even_alongside_an_incidental_traceback() -> None:
    mixed_tail = ENGINE_CRASH_TAIL + "\n" + PYTEST_FAILURE_TAIL
    assert ClassifySupport.attribute_failure(1, mixed_tail) is FailureClass.WORK


def test_engine_crash_classifies_as_engine() -> None:
    assert ClassifySupport.attribute_failure(1, ENGINE_CRASH_TAIL) is FailureClass.ENGINE


def test_timeout_exit_code_classifies_as_engine() -> None:
    assert ClassifySupport.attribute_failure(124, "process timed out") is FailureClass.ENGINE


def test_sigkill_exit_code_classifies_as_engine() -> None:
    assert ClassifySupport.attribute_failure(137, "killed") is FailureClass.ENGINE


def test_vibey_internal_error_classifies_as_vibey() -> None:
    assert ClassifySupport.attribute_failure(1, VIBEY_BUG_TAIL) is FailureClass.VIBEY


def test_clean_exit_classifies_as_work() -> None:
    assert ClassifySupport.attribute_failure(0, "") is FailureClass.WORK


def test_unrecognized_nonzero_exit_defaults_to_work() -> None:
    assert ClassifySupport.attribute_failure(1, "something odd happened") is FailureClass.WORK


# --- Partial branch coverage for per-engine classifiers -----------------------


def test_claudeloop_fallback_available_on_unrecognized_state() -> None:
    result = ClassifySupport.classify_capacity(
        EngineId.CLAUDELOOP, {"capacity": {"state": "unknown_state"}}
    )
    assert isinstance(result, Available)


def test_codexloop_fallback_available_on_unrecognized_error_code() -> None:
    result = ClassifySupport.classify_capacity(
        EngineId.CODEXLOOP, {"error": {"code": "unknown_code"}}
    )
    assert isinstance(result, Available)


def test_parse_dt_returns_none_for_non_string() -> None:
    from vibey.infrastructure.engine.services.classify_support import ClassifySupport

    assert ClassifySupport._parse_dt(None) is None
    assert ClassifySupport._parse_dt(12345) is None


# ── claudeloop's real capacity shape, and its backend misconfiguration ───────


@pytest.mark.parametrize("engine_id", [EngineId.CLAUDELOOP, EngineId.CLAUDELOOP_LOCAL])
@pytest.mark.parametrize(
    "name, expected",
    [
        ("CreditsExhausted", CreditsExhausted),
        ("WindowExhausted", WindowExhausted),
        ("AuthenticationFailed", AuthenticationFailed),
        ("BackendMisconfigured", AuthenticationFailed),
        ("Available", Available),
    ],
)
def test_claudeloop_capacity_is_read_as_the_class_name_it_really_writes(
    engine_id: EngineId, name: str, expected: type
) -> None:
    """claudeloop's runner writes `"capacity": "CreditsExhausted"` -- the class name --
    on `turn.completed`. The classifier only understood a mapping with a `state`, so
    every real payload read as Available, credits exhaustion included."""
    assert isinstance(ClassifySupport.classify_capacity(engine_id, {"capacity": name}), expected)


def test_a_capacity_name_claudeloop_never_wrote_is_available() -> None:
    assert isinstance(
        ClassifySupport.classify_capacity(EngineId.CLAUDELOOP, {"capacity": "Mystery"}), Available
    )


def test_a_credits_class_name_still_never_carries_a_resets_at() -> None:
    state = ClassifySupport.classify_capacity(
        EngineId.CLAUDELOOP_LOCAL, {"capacity": "CreditsExhausted"}
    )
    assert isinstance(state, CreditsExhausted)
    assert not hasattr(state, "resets_at")


def test_a_misconfigured_backend_is_terminal_and_names_its_reason() -> None:
    """Waiting fixes nothing here, so never WindowExhausted; and it is not a credits
    event, so never CreditsExhausted. The same terminal state qwenloop's
    `configuration_error` maps to."""
    state = ClassifySupport.classify_capacity(
        EngineId.CLAUDELOOP_LOCAL,
        {
            "capacity": {
                "state": "backend_misconfigured",
                "reason": "unreachable",
                "detail": "Connection refused",
            }
        },
    )

    assert state == AuthenticationFailed(
        detail="backend misconfigured: unreachable: Connection refused"
    )


def test_a_misconfigured_backend_without_detail_still_says_what_it_is() -> None:
    state = ClassifySupport.classify_capacity(
        EngineId.CLAUDELOOP, {"capacity": {"state": "backend_misconfigured", "reason": None}}
    )

    assert state == AuthenticationFailed(detail="backend misconfigured")


def test_exit_78_is_the_engines_configuration_not_the_work() -> None:
    assert (
        ClassifySupport.attribute_failure(78, "backend misconfigured (unreachable)")
        is FailureClass.ENGINE
    )


def test_a_failing_test_suite_still_wins_over_exit_78() -> None:
    assert (
        ClassifySupport.attribute_failure(78, "FAILED tests/test_x.py::test_y") is FailureClass.WORK
    )
