# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a test run is, how it is keyed and how its outcome is classified (sub-doctrine 8.e,
ADR-0045 sections 5 and 6, issue #444).

The module is imported whole, never by name: its classes begin with `Test`, and pytest would try to
collect one imported into this namespace.
"""

import dataclasses
import hashlib

import pytest

from vibey.domain.engine import test_harness as th
from vibey.domain.engine.interfaces import test_harness_interface as ti

ONE = "6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b"
TWO = "d4735e3a265e16eee03f59718b9b5d03019c07d8b6c51f90da3a666eec13ab35"


def _selection(**change: object) -> th.TestSelection:
    base: dict[str, object] = {
        "command": ("uv", "run"),
        "argv": ("-q",),
        "gates": (th.CoverageGate("a/*", 100),),
    }
    return th.TestSelection(**{**base, **change})  # type: ignore[arg-type]


def _environment(**change: object) -> th.TestEnvironment:
    base: dict[str, object] = {
        "python": "3.12",
        "distributions": "d",
        "database": "pg",
        "values": [("B", "2"), ("A", "1")],
    }
    return th.TestEnvironment.from_values(**{**base, **change})  # type: ignore[arg-type]


def test_gate_parse_splits_on_the_last_equals_sign() -> None:
    assert th.CoverageGate.parse("src/vibey/domain/*=100") == th.CoverageGate(
        "src/vibey/domain/*", 100
    )
    assert th.CoverageGate.parse("a*=0").fail_under == 0


@pytest.mark.parametrize(
    "text", ["x=101", "x=-1", "=5", "x", "x=a", "x=", "x=1.5", "a=b=5", "x\x00=5"]
)
def test_gate_bounds_and_malformed_text(text: str) -> None:
    with pytest.raises(ValueError, match=r"include|fail_under|INCLUDE=MIN"):
        th.CoverageGate.parse(text)


def test_a_gate_refuses_a_bool_and_a_bad_include_directly() -> None:
    with pytest.raises(ValueError, match="fail_under"):
        th.CoverageGate("x", True)
    with pytest.raises(ValueError, match="include"):
        th.CoverageGate("", 1)
    with pytest.raises(ValueError, match="include"):
        th.CoverageGate("a=b", 1)
    assert th.CoverageGate("x", 100).fail_under == 100


def test_malformed_gate_text_says_what_a_gate_is() -> None:
    with pytest.raises(ValueError, match="a gate is INCLUDE=MIN, got 'x'"):
        th.CoverageGate.parse("x")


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
    } == th.TestSelection.CACHE_DEPENDENT_FLAGS


@pytest.mark.parametrize("flag", sorted(th.TestSelection.CACHE_DEPENDENT_FLAGS))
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
    patterns = th.EnvNamePatterns(("VIBEY_*", "CI", "_X1"))
    assert patterns.matches("VIBEY_DB") and patterns.matches("VIBEY_")
    assert patterns.matches("CI") and patterns.matches("_X1")
    assert not patterns.matches("CIX") and not patterns.matches("VIBEY")
    assert not th.EnvNamePatterns(()).matches("CI")
    environ = {"Z": "z", "VIBEY_B": "b", "VIBEY_A": "a", "CI": "1"}
    assert patterns.select(environ) == (("CI", "1"), ("VIBEY_A", "a"), ("VIBEY_B", "b"))


@pytest.mark.parametrize("bad", ["", "1A", "A-B", "A*B", "**", "A.B", "*"])
def test_env_patterns_reject_a_bad_pattern(bad: str) -> None:
    with pytest.raises(ValueError, match="patterns must match"):
        th.EnvNamePatterns((bad,))


def test_value_digest_is_sha256_of_utf8() -> None:
    assert th.ValueDigest.of("1") == ONE
    assert th.ValueDigest.of("\u00e9") == hashlib.sha256("\u00e9".encode()).hexdigest()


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
        th.TestEnvironment("p", "d", "db", (("B", "x"), ("A", "y")))
    with pytest.raises(ValueError, match="strictly increasing"):
        th.TestEnvironment("p", "d", "db", (("A", "x"), ("A", "y")))
    with pytest.raises(ValueError, match="strictly increasing"):
        _environment(values=[("A", "1"), ("A", "2")])
    assert th.TestEnvironment("p", "d", "db", ()).env == ()


def test_canonical_json_is_exact() -> None:
    assert th.TestRunKey.canonical("t1", _selection(), _environment()) == (
        '{"environment":{"database":"pg","distributions":"d","env":{"A":"'
        + ONE
        + '","B":"'
        + TWO
        + '"},"python":"3.12"},"schema":"vibey.test.key/1","selection":{"argv":["-q"],'
        '"command":["uv","run"],"gates":[["a/*",100]]},"tree":"t1"}'
    )
    assert th.TestRunKey.SCHEMA == "vibey.test.key/1"


def test_canonical_json_is_ascii_only() -> None:
    canonical = th.TestRunKey.canonical("t\u00e9", _selection(), _environment())
    assert canonical.isascii() and "\\u00e9" in canonical
    assert len(th.TestRunKey.derive("t\u00e9", _selection(), _environment())) == 64


def _variants() -> list[tuple[str, str, th.TestSelection, th.TestEnvironment]]:
    return [
        ("tree", "t2", _selection(), _environment()),
        ("command", "t1", _selection(command=("uv", "go")), _environment()),
        ("argv", "t1", _selection(argv=("-x",)), _environment()),
        ("gate include", "t1", _selection(gates=(th.CoverageGate("b/*", 100),)), _environment()),
        ("gate minimum", "t1", _selection(gates=(th.CoverageGate("a/*", 99),)), _environment()),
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
    tree: str, selection: th.TestSelection, environment: th.TestEnvironment
) -> None:
    base = th.TestRunKey.derive("t1", _selection(), _environment())
    assert th.TestRunKey.derive(tree, selection, environment) != base


def test_key_ignores_env_order() -> None:
    forward = _environment(values=[("A", "1"), ("B", "2")])
    backward = _environment(values=[("B", "2"), ("A", "1")])
    assert th.TestRunKey.derive("t", _selection(), forward) == th.TestRunKey.derive(
        "t", _selection(), backward
    )


def test_machine_load_rejects_negative_load() -> None:
    assert th.MachineLoad(0.0, 1.5, 2.0, None).cpu_count is None
    assert th.MachineLoad(0.1, 0.2, 0.3, 8).cpu_count == 8
    for field in ("load1", "load5", "load15"):
        values = {"load1": 0.0, "load5": 0.0, "load15": 0.0, "cpu_count": 4, field: -0.1}
        with pytest.raises(ValueError, match=field):
            th.MachineLoad(**values)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="load1"):
        th.MachineLoad(float("nan"), 0.0, 0.0, 1)


@pytest.mark.parametrize(
    ("exit_code", "timed_out", "gate_failures", "expected"),
    [
        (None, False, 0, th.TestOutcome.CRASHED),
        (-9, False, 0, th.TestOutcome.CRASHED),
        (3, False, 0, th.TestOutcome.CRASHED),
        (0, False, 0, th.TestOutcome.PASSED),
        (0, False, 1, th.TestOutcome.FAILED),
        (1, False, 0, th.TestOutcome.FAILED),
        (2, False, 0, th.TestOutcome.FAILED),
        (4, False, 0, th.TestOutcome.FAILED),
        (5, False, 0, th.TestOutcome.FAILED),
        (7, False, 0, th.TestOutcome.FAILED),
        (0, True, 0, th.TestOutcome.TIMED_OUT),
        (None, True, 0, th.TestOutcome.TIMED_OUT),
        (3, True, 0, th.TestOutcome.TIMED_OUT),
    ],
)
def test_outcome_table(
    exit_code: int | None, timed_out: bool, gate_failures: int, expected: th.TestOutcome
) -> None:
    policy = th.TestOutcomePolicy()
    assert policy.classify(exit_code, timed_out=timed_out, gate_failures=gate_failures) is expected


def test_outcome_reusable_and_dead_letter_sets() -> None:
    reusable = {o for o in th.TestOutcome if o.is_reusable()}
    dead = {o for o in th.TestOutcome if o.is_dead_letter()}
    assert reusable == {th.TestOutcome.PASSED, th.TestOutcome.FAILED}
    assert dead == {th.TestOutcome.CRASHED, th.TestOutcome.TIMED_OUT, th.TestOutcome.UNEXECUTABLE}
    assert th.TestOutcome.ABANDONED not in reusable | dead
    assert [o.value for o in th.TestOutcome] == [
        "passed",
        "failed",
        "crashed",
        "timed_out",
        "unexecutable",
        "abandoned",
    ]


def test_route_mode_parse() -> None:
    assert th.TestRouteMode.parse(" Locked ") is th.TestRouteMode.LOCKED
    assert th.TestRouteMode.parse("off") is th.TestRouteMode.OFF
    assert th.TestRouteMode.parse("QUEUE") is th.TestRouteMode.QUEUE
    with pytest.raises(
        ValueError, match="vibey_harness_route must be one of off, locked, queue; got 'sometimes'"
    ):
        th.TestRouteMode.parse("sometimes")


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(th.CoverageGate("x", 1), ti.CoverageGateInterface)
    assert isinstance(_selection(), ti.TestSelectionInterface)
    assert isinstance(_environment(), ti.TestEnvironmentInterface)
    assert isinstance(th.EnvNamePatterns(()), ti.EnvNamePatternsInterface)
    assert isinstance(th.ValueDigest(), ti.ValueDigestInterface)
    assert isinstance(th.TestRunKey(), ti.TestRunKeyInterface)
    assert isinstance(th.TestOutcomePolicy(), ti.TestOutcomePolicyInterface)
    assert isinstance(th.VALUE_DIGEST, ti.ValueDigestInterface)
    assert isinstance(th.TEST_RUN_KEY, ti.TestRunKeyInterface)
    assert isinstance(th.TEST_OUTCOME_POLICY, ti.TestOutcomePolicyInterface)


def test_values_are_frozen() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        _selection().argv = ()  # type: ignore[misc]
