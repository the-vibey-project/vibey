# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a test run is, how it is keyed and how its outcome is classified (sub-doctrine 8.e,
ADR-0045 sections 5 and 6, issue #444).

The module is imported whole, never by name: its classes begin with `Test`, and pytest would try to
collect one imported into this namespace.
"""

import dataclasses
import hashlib

import pytest

from vibey.domain.engine.models.machine_load import MachineLoad
from vibey.domain.engine.models.test_environment import (
    TestEnvironment,
)
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_route_mode import TestRouteMode
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.services.coverage_gate import CoverageGate
from vibey.domain.engine.services.env_name_patterns import EnvNamePatterns
from vibey.domain.engine.services.interfaces.coverage_gate_interface import CoverageGateInterface
from vibey.domain.engine.services.interfaces.env_name_patterns_interface import (
    EnvNamePatternsInterface,
)
from vibey.domain.engine.services.interfaces.test_outcome_policy_interface import (
    TestOutcomePolicyInterface,
)
from vibey.domain.engine.services.interfaces.test_run_key_interface import TestRunKeyInterface
from vibey.domain.engine.services.interfaces.value_digest_interface import ValueDigestInterface
from vibey.domain.engine.services.test_harness import TestHarness
from vibey.domain.engine.services.test_outcome_policy import TestOutcomePolicy
from vibey.domain.engine.services.test_run_key import TestRunKey
from vibey.domain.engine.services.value_digest import ValueDigest

ONE = "6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b"
TWO = "d4735e3a265e16eee03f59718b9b5d03019c07d8b6c51f90da3a666eec13ab35"


def _selection(**change: object) -> TestSelection:
    base: dict[str, object] = {
        "command": ("uv", "run"),
        "argv": ("-q",),
        "gates": (CoverageGate("a/*", 100),),
    }
    return TestSelection(**{**base, **change})  # type: ignore[arg-type]


def _environment(**change: object) -> TestEnvironment:
    base: dict[str, object] = {
        "python": "3.12",
        "distributions": "d",
        "database": "pg",
        "values": [("B", "2"), ("A", "1")],
    }
    return TestEnvironment.from_values(**{**base, **change})  # type: ignore[arg-type]


def test_gate_parse_splits_on_the_last_equals_sign() -> None:
    assert CoverageGate.parse("src/vibey/domain/*=100") == CoverageGate("src/vibey/domain/*", 100)
    assert CoverageGate.parse("a*=0").fail_under == 0


@pytest.mark.parametrize(
    "text", ["x=101", "x=-1", "=5", "x", "x=a", "x=", "x=1.5", "a=b=5", "x\x00=5"]
)
def test_gate_bounds_and_malformed_text(text: str) -> None:
    with pytest.raises(ValueError, match=r"include|fail_under|INCLUDE=MIN"):
        CoverageGate.parse(text)


def test_a_gate_refuses_a_bool_and_a_bad_include_directly() -> None:
    with pytest.raises(ValueError, match="fail_under"):
        CoverageGate("x", True)
    with pytest.raises(ValueError, match="include"):
        CoverageGate("", 1)
    with pytest.raises(ValueError, match="include"):
        CoverageGate("a=b", 1)
    assert CoverageGate("x", 100).fail_under == 100


def test_malformed_gate_text_says_what_a_gate_is() -> None:
    with pytest.raises(ValueError, match="a gate is INCLUDE=MIN, got 'x'"):
        CoverageGate.parse("x")


def test_selection_rejects_nul_and_an_empty_command() -> None:
    with pytest.raises(ValueError, match="command must not be empty"):
        _selection(command=())
    with pytest.raises(ValueError, match="command must not contain NUL"):
        _selection(command=("a\x00b",))
    with pytest.raises(ValueError, match="argv must not contain NUL"):
        _selection(argv=("a\x00b",))


def test_the_cache_dependent_flags_are_exactly_the_ten() -> None:
    assert {
        "--lf",
        "--last-failed",
        "--ff",
        "--failed-first",
        "--nf",
        "--new-first",
        "--sw",
        "--stepwise",
        "--sw-skip",
        "--stepwise-skip",
    } == TestSelection.CACHE_DEPENDENT_FLAGS


@pytest.mark.parametrize("flag", sorted(TestSelection.CACHE_DEPENDENT_FLAGS))
def test_selection_is_not_reusable_with_a_cache_flag(flag: str) -> None:
    assert _selection(argv=("-q", flag)).reusable is False
    assert _selection(argv=("-q",)).reusable is True


@pytest.mark.parametrize(
    ("argv", "expected"),
    [(("--cov",), True), (("--cov=vibey",), True), (("--cov-report=",), False), (("-q",), False)],
)
def test_selection_collects_coverage(argv: tuple[str, ...], expected: bool) -> None:
    assert _selection(argv=argv).collects_coverage is expected


def test_env_patterns_prefix_and_exact_matches() -> None:
    patterns = EnvNamePatterns(("VIBEY_*", "CI", "_X1"))
    assert patterns.matches("VIBEY_DB") and patterns.matches("VIBEY_")
    assert patterns.matches("CI") and patterns.matches("_X1")
    assert not patterns.matches("CIX") and not patterns.matches("VIBEY")
    assert not EnvNamePatterns(()).matches("CI")
    environ = {"Z": "z", "VIBEY_B": "b", "VIBEY_A": "a", "CI": "1"}
    assert patterns.select(environ) == (("CI", "1"), ("VIBEY_A", "a"), ("VIBEY_B", "b"))


@pytest.mark.parametrize("bad", ["", "1A", "A-B", "A*B", "**", "A.B", "*"])
def test_env_patterns_reject_a_bad_pattern(bad: str) -> None:
    with pytest.raises(ValueError, match="patterns must match"):
        EnvNamePatterns((bad,))


def test_value_digest_is_sha256_of_utf8() -> None:
    assert ValueDigest.of("1") == ONE
    assert ValueDigest.of("\u00e9") == hashlib.sha256("\u00e9".encode()).hexdigest()


def test_environment_from_values_digests_and_sorts() -> None:
    environment = _environment()
    assert environment.env == (("A", ONE), ("B", TWO))
    assert (environment.python, environment.distributions, environment.database) == (
        "3.12",
        "d",
        "pg",
    )


def test_environment_rejects_unsorted_or_duplicate_names() -> None:
    with pytest.raises(ValueError, match="strictly increasing"):
        TestEnvironment("p", "d", "db", (("B", "x"), ("A", "y")))
    with pytest.raises(ValueError, match="strictly increasing"):
        TestEnvironment("p", "d", "db", (("A", "x"), ("A", "y")))
    with pytest.raises(ValueError, match="strictly increasing"):
        _environment(values=[("A", "1"), ("A", "2")])
    assert TestEnvironment("p", "d", "db", ()).env == ()


def test_canonical_json_is_exact() -> None:
    assert TestRunKey.canonical("t1", _selection(), _environment()) == (
        '{"environment":{"database":"pg","distributions":"d","env":{"A":"'
        + ONE
        + '","B":"'
        + TWO
        + '"},"python":"3.12"},"schema":"vibey.test.key/1","selection":{"argv":["-q"],'
        '"command":["uv","run"],"gates":[["a/*",100]]},"tree":"t1"}'
    )
    assert TestRunKey.SCHEMA == "vibey.test.key/1"


def test_canonical_json_is_ascii_only() -> None:
    canonical = TestRunKey.canonical("t\u00e9", _selection(), _environment())
    assert canonical.isascii() and "\\u00e9" in canonical
    assert len(TestRunKey.derive("t\u00e9", _selection(), _environment())) == 64


def _variants() -> list[tuple[str, str, TestSelection, TestEnvironment]]:
    return [
        ("tree", "t2", _selection(), _environment()),
        ("command", "t1", _selection(command=("uv", "go")), _environment()),
        ("argv", "t1", _selection(argv=("-x",)), _environment()),
        ("gate include", "t1", _selection(gates=(CoverageGate("b/*", 100),)), _environment()),
        ("gate minimum", "t1", _selection(gates=(CoverageGate("a/*", 99),)), _environment()),
        ("no gate", "t1", _selection(gates=()), _environment()),
        ("python", "t1", _selection(), _environment(python="3.13")),
        ("distributions", "t1", _selection(), _environment(distributions="e")),
        ("database", "t1", _selection(), _environment(database="pg18")),
        ("an env value", "t1", _selection(), _environment(values=[("B", "3"), ("A", "1")])),
        ("an env name", "t1", _selection(), _environment(values=[("B", "2"), ("C", "1")])),
    ]


@pytest.mark.parametrize(
    ("tree", "selection", "environment"),
    [(t, s, e) for _, t, s, e in _variants()],
    ids=[name for name, *_ in _variants()],
)
def test_key_changes_with_each_component(
    tree: str, selection: TestSelection, environment: TestEnvironment
) -> None:
    base = TestRunKey.derive("t1", _selection(), _environment())
    assert TestRunKey.derive(tree, selection, environment) != base


def test_key_ignores_env_order() -> None:
    forward = _environment(values=[("A", "1"), ("B", "2")])
    backward = _environment(values=[("B", "2"), ("A", "1")])
    assert TestRunKey.derive("t", _selection(), forward) == TestRunKey.derive(
        "t", _selection(), backward
    )


def test_machine_load_rejects_negative_load() -> None:
    assert MachineLoad(0.0, 1.5, 2.0, None).cpu_count is None
    assert MachineLoad(0.1, 0.2, 0.3, 8).cpu_count == 8
    for field in ("load1", "load5", "load15"):
        values = {"load1": 0.0, "load5": 0.0, "load15": 0.0, "cpu_count": 4, field: -0.1}
        with pytest.raises(ValueError, match=field):
            MachineLoad(**values)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="load1"):
        MachineLoad(float("nan"), 0.0, 0.0, 1)


@pytest.mark.parametrize(
    ("exit_code", "timed_out", "gate_failures", "expected"),
    [
        (None, False, 0, TestOutcome.CRASHED),
        (-9, False, 0, TestOutcome.CRASHED),
        (3, False, 0, TestOutcome.CRASHED),
        (0, False, 0, TestOutcome.PASSED),
        (0, False, 1, TestOutcome.FAILED),
        (1, False, 0, TestOutcome.FAILED),
        (2, False, 0, TestOutcome.FAILED),
        (4, False, 0, TestOutcome.FAILED),
        (5, False, 0, TestOutcome.FAILED),
        (7, False, 0, TestOutcome.FAILED),
        (0, True, 0, TestOutcome.TIMED_OUT),
        (None, True, 0, TestOutcome.TIMED_OUT),
        (3, True, 0, TestOutcome.TIMED_OUT),
    ],
)
def test_outcome_table(
    exit_code: int | None, timed_out: bool, gate_failures: int, expected: TestOutcome
) -> None:
    policy = TestOutcomePolicy()
    assert policy.classify(exit_code, timed_out=timed_out, gate_failures=gate_failures) is expected


def test_outcome_reusable_and_dead_letter_sets() -> None:
    reusable = {o for o in TestOutcome if o.is_reusable()}
    dead = {o for o in TestOutcome if o.is_dead_letter()}
    assert reusable == {TestOutcome.PASSED, TestOutcome.FAILED}
    assert dead == {TestOutcome.CRASHED, TestOutcome.TIMED_OUT, TestOutcome.UNEXECUTABLE}
    assert TestOutcome.ABANDONED not in reusable | dead
    assert [o.value for o in TestOutcome] == [
        "passed",
        "failed",
        "crashed",
        "timed_out",
        "unexecutable",
        "abandoned",
    ]


def test_route_mode_parse() -> None:
    assert TestRouteMode.parse(" Locked ") is TestRouteMode.LOCKED
    assert TestRouteMode.parse("off") is TestRouteMode.OFF
    assert TestRouteMode.parse("QUEUE") is TestRouteMode.QUEUE
    with pytest.raises(
        ValueError, match="vibey_harness_route must be one of off, locked, queue; got 'sometimes'"
    ):
        TestRouteMode.parse("sometimes")


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(CoverageGate("x", 1), CoverageGateInterface)
    assert isinstance(_selection(), TestSelection)
    assert isinstance(_environment(), TestEnvironment)
    assert isinstance(EnvNamePatterns(()), EnvNamePatternsInterface)
    assert isinstance(ValueDigest(), ValueDigestInterface)
    assert isinstance(TestRunKey(), TestRunKeyInterface)
    assert isinstance(TestOutcomePolicy(), TestOutcomePolicyInterface)
    assert isinstance(TestHarness.value_digest(), ValueDigestInterface)
    assert isinstance(TestHarness.test_run_key(), TestRunKeyInterface)
    assert isinstance(TestHarness.test_outcome_policy(), TestOutcomePolicyInterface)


def test_values_are_frozen() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        _selection().argv = ()  # type: ignore[misc]
