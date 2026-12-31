# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which stored settings a refresh may change, and when it must not."""

import pytest

from vibey.domain.engine.models.config_refresh_refused import ConfigRefreshRefused
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.config_refresh import ConfigRefresh

REFRESH = ConfigRefresh()
STORED = {"gates": {"timeout_seconds": 5}, "max_cycle_dollars": 3.0, "build": {"a": 1}}
DECLARED = {"gates": {"test_command": "uv run pytest", "working_directory": "backend"}}


def _blockers(**overrides: object) -> tuple[str, ...]:
    arguments: dict[str, object] = {
        "phase": Phase.BUILD,
        "cycle": 1,
        "max_cycles": 3,
        "stored": STORED,
        "changes": REFRESH.changes(STORED, DECLARED, ("gates",)),
        "planned": (),
        "leased": 0,
        "replan": False,
    }
    arguments.update(overrides)
    return REFRESH.blockers(**arguments)  # type: ignore[arg-type]


def test_gates_is_the_default_and_wide_reaching_tables_are_refused() -> None:
    assert REFRESH.tables(()) == ("gates",)
    assert REFRESH.tables(("build", "gates", "build")) == ("build", "gates")
    for name in (
        "engine_environment",
        "isolation",
        "publish",
        "media",
        "human_gates",
        "loop_profile",
        "engines",
        "ledger",
        "nope",
    ):
        with pytest.raises(ConfigRefreshRefused, match=name):
            REFRESH.tables((name,))


def test_a_named_table_becomes_what_the_file_says_and_nothing_else_moves() -> None:
    (change,) = REFRESH.changes(STORED, DECLARED, ("gates",))

    assert change.table == "gates"
    assert change.keys == ("test_command", "timeout_seconds", "working_directory")
    merged = REFRESH.merged(STORED, (change,))
    assert merged == {**STORED, "gates": DECLARED["gates"]}
    assert REFRESH.changes(STORED, {}, ("design",)) == ()
    (removed,) = REFRESH.changes(STORED, {}, ("build",))
    assert removed.value is None and "build" not in REFRESH.merged(STORED, (removed,))


def test_queued_commands_that_break_the_new_declaration_block_it() -> None:
    planned = (("ws", "pytest backend/tests/x.py"),)

    (blocker,) = _blockers(planned=planned)

    assert "'ws'" in blocker and "--replan" in blocker
    assert _blockers(planned=planned, replan=True) == ()
    assert _blockers(planned=(("ws", "uv run pytest tests/x.py"),)) == ()


def test_running_work_blocks_it() -> None:
    assert "1 job" in _blockers(leased=1)[0]


@pytest.mark.parametrize(
    ("overrides", "said"),
    [({"phase": Phase.REVIEW}, "BUILD"), ({"cycle": 3}, "max_cycles")],
)
def test_replanning_needs_build_and_a_spare_cycle(overrides: dict[str, object], said: str) -> None:
    (blocker,) = _blockers(replan=True, **overrides)

    assert said in blocker


def test_commands_are_read_from_a_job_payload() -> None:
    payload = {"verification": {"commands": ["pytest", "ruff check ."]}}

    assert REFRESH.commands("ws", payload) == (("ws", "pytest"), ("ws", "ruff check ."))
    assert REFRESH.commands("ws", {}) == ()
    assert REFRESH.commands("ws", {"verification": {"commands": "x"}}) == ()


def test_a_phase_this_vibey_does_not_know_blocks_it() -> None:
    assert "'later' is not one this vibey knows" in _blockers(phase=UnrecognizedPhase("later"))[0]


def test_a_command_that_cannot_be_split_is_left_to_the_gate() -> None:
    assert _blockers(planned=(("ws", "pytest 'x"),)) == ()


def test_replanning_refuses_the_persons_own_commands_that_no_longer_fit() -> None:
    (blocker,) = _blockers(replan=True, kept=(("direct", "pytest backend/tests/x.py"),))

    assert "your own check" in blocker
    assert _blockers(replan=True, kept=(("direct", "uv run pytest tests/x.py"),)) == ()


def test_only_skip_moves_in_the_deploy_table() -> None:
    stored = {"deploy": {"target": "openstack", "iac": "heat"}}
    declared = {"deploy": {"target": "azure", "iac": "arm", "skip": True}}

    assert REFRESH.tables(("deploy",)) == ("deploy",)
    (change,) = REFRESH.changes(stored, declared, ("deploy",))

    assert change.keys == ("skip",)
    assert change.value == {"target": "openstack", "iac": "heat", "skip": True}
    assert REFRESH.held_back(stored, declared) == ("deploy.iac", "deploy.target")


def test_skip_is_added_to_a_project_that_stored_no_deploy_table() -> None:
    (change,) = REFRESH.changes({}, {"deploy": {"skip": True, "target": "azure"}}, ("deploy",))

    assert change.value == {"skip": True}


def test_a_removed_skip_goes_and_takes_an_emptied_table_with_it() -> None:
    (change,) = REFRESH.changes({"deploy": {"skip": True}}, {}, ("deploy",))
    assert change.value is None

    (kept,) = REFRESH.changes({"deploy": {"skip": True, "target": "azure"}}, {}, ("deploy",))
    assert kept.value == {"target": "azure"}


@pytest.mark.parametrize(
    ("stored", "declared"),
    [
        ({}, {}),
        ({}, {"deploy": {"target": "azure"}}),
        ({"deploy": {}}, {}),
        ({"deploy": {"skip": True}}, {"deploy": {"skip": True, "target": "azure"}}),
    ],
)
def test_a_deploy_table_whose_skip_matches_is_not_a_change(
    stored: dict[str, object], declared: dict[str, object]
) -> None:
    assert REFRESH.changes(stored, declared, ("deploy",)) == ()


def test_nothing_is_held_back_when_only_skip_differs() -> None:
    assert REFRESH.held_back({}, {"deploy": {"skip": True}}) == ()
    assert REFRESH.held_back({}, {}) == ()
