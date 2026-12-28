# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ETERNITY on this host (#1178): the table, the lane lock, the rest, and the report."""

from pathlib import Path

import pytest

from vibey.domain.engine.models.eternity_decision import EternityDecision
from vibey.domain.engine.models.eternity_envelope import EternityEnvelope
from vibey.domain.engine.models.eternity_state import EternityState
from vibey.domain.engine.models.host_reading import HostReading
from vibey.domain.engine.services.eternity_policy import EternityPolicy
from vibey.infrastructure.engine.services.host_eternity_gate import HostEternityGate
from vibey.infrastructure.gh.models.pressure_reading import PressureReading


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class _Host:
    def __init__(self) -> None:
        self.reading = PressureReading(0.5, 10, 1.0, 8.0, 1.0, "darwin")

    def __call__(self) -> PressureReading:
        return self.reading


def _gate(tmp_path: Path, host: _Host, clock: _Clock) -> HostEternityGate:
    return HostEternityGate(EternityEnvelope(), sample=host, lane=tmp_path / "lane", clock=clock)


def test_one_lane_at_a_time_then_a_rest_that_keeps_the_duty_cycle(tmp_path: Path) -> None:
    host, clock = _Host(), _Clock()
    gate, other = _gate(tmp_path, host, clock), _gate(tmp_path, host, clock)

    assert gate.admit() is None
    own = gate.admit()
    assert own is not None and own.cause == "lane"
    theirs = other.admit()
    assert theirs is not None and "another vibey worker" in theirs.detail

    clock.now += 80
    gate.release(worked=True)
    gate.release(worked=True)  # already given back
    rest = gate.admit()
    assert rest is not None and (rest.cause, rest.detail) == ("rest", "resting for 20s")
    assert other.admit() is None
    other.release(worked=False)

    clock.now += 20
    assert gate.admit() is None
    gate.release(worked=False)
    assert gate.admit() is None
    gate.release(worked=False)


def test_a_strained_host_is_held(tmp_path: Path) -> None:
    host = _Host()
    host.reading = PressureReading(0.05, None, None, None, None, "linux")
    hold = _gate(tmp_path, host, _Clock()).admit()
    assert hold is not None and hold.cause == "host"


def test_describe_says_the_limits_the_host_and_what_is_unmeasured(tmp_path: Path) -> None:
    host = _Host()
    gate = _gate(tmp_path, host, _Clock())
    text = "\n".join(gate.describe())
    assert "duty cycle: 80%" in text and "host now: may run" in text
    assert "unmeasured: swap rate" in text
    host.reading = PressureReading(0.05, 1, 1.0, 0.0, 1.0, "linux")
    text = "\n".join(gate.describe())
    assert "backing off" in text and "load" in text.split("unmeasured: ")[1]
    assert gate.admit() is not None  # describe took nothing and remembered nothing


def test_nothing_unmeasured_is_listed_when_all_is_read(tmp_path: Path) -> None:
    host = _Host()
    clock = _Clock()
    gate = _gate(tmp_path, host, clock)
    assert gate.admit() is None
    gate.release(worked=False)
    clock.now += 60
    assert gate.admit() is None
    gate.release(worked=False)
    host.reading = PressureReading(None, None, None, None, None, "linux")
    assert "unmeasured: free memory" in "\n".join(gate.describe())


def test_a_policy_that_measured_everything_leaves_the_unmeasured_line_out(tmp_path: Path) -> None:
    class _Measured(EternityPolicy):
        def judge(
            self,
            state: EternityState,
            reading: HostReading,
            envelope: EternityEnvelope,
            now: float,
        ) -> EternityDecision:
            return EternityDecision(state)

    gate = HostEternityGate(
        EternityEnvelope(), sample=_Host(), lane=tmp_path / "lane", policy=_Measured()
    )

    text = "\n".join(gate.describe())
    assert "unmeasured" not in text
    assert "host now: may run" in text and "lane lock: " in text


def test_off_unless_declared_forced_or_set_in_the_environment(tmp_path: Path) -> None:
    home = tmp_path
    build = HostEternityGate.from_table
    assert build({}, home=home, environ={}) is None
    assert build({}, home=home, environ={}, force=True, system="Linux") is not None
    assert build({}, home=home, environ={"VIBEY_ETERNITY": "1"}, system="Darwin") is not None
    assert build({"enabled": True}, home=home, environ={"VIBEY_ETERNITY": "off"}) is None
    declared = build(
        {"enabled": True, "duty_cycle": 0.5, "lock_file": str(tmp_path / "x")},
        home=home,
        environ={},
    )
    assert declared is not None and "duty cycle: 50%" in "\n".join(declared.describe())


@pytest.mark.parametrize(
    ("table", "said"),
    [({"speed": 1}, "no key 'speed'"), ({"enabled": "yes"}, "enabled must be")],
)
def test_a_bad_table_is_refused_by_name(
    tmp_path: Path, table: dict[str, object], said: str
) -> None:
    with pytest.raises(ValueError, match=said):
        HostEternityGate.from_table(table, home=tmp_path, environ={})


def test_from_toml_reads_the_folders_file(tmp_path: Path) -> None:
    path = tmp_path / "vibey.toml"
    assert HostEternityGate.from_toml(path, home=tmp_path, environ={}) is None
    path.write_text("[eternity]\nenabled = true\n", encoding="utf-8")
    assert HostEternityGate.from_toml(path, home=tmp_path, environ={}) is not None
    path.write_text("eternity = 3\n", encoding="utf-8")
    with pytest.raises(ValueError, match="must be a table"):
        HostEternityGate.from_toml(path, home=tmp_path, environ={})
