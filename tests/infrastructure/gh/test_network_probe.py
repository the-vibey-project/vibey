# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`NetworkProbe`: declared endpoints sampled for reachability, loss and steadiness (#799)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.fakes.endpoint_connector import ScriptedEndpointConnector
from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
    MaterialProbeInterface,
)
from vibey.infrastructure.gh.services.interfaces.network_probe_interface import (
    NetworkProbeInterface,
)
from vibey.infrastructure.gh.services.network_probe import NetworkProbe
from vibey.infrastructure.gh.services.pipeline import Pipeline

LOCAL = "tcp://127.0.0.1:5672"
FORGE = "https://forge.example/api"
STAGES = tuple(stage.name for stage in Pipeline().path("main-validation", "install"))


def measured(
    endpoints: tuple[tuple[str, tuple[str, ...]], ...],
    connector: ScriptedEndpointConnector,
    *,
    offline: bool = False,
    samples: int = 3,
) -> tuple[Coordinate, Coordinate, Coordinate]:
    probe = NetworkProbe(endpoints, connector=connector, samples=samples, timeout_s=2.0)
    return probe.measure(Pipeline().path("main", "develop"), offline=offline, at=4.0)


def test_the_probe_declares_its_seams() -> None:
    probe = NetworkProbe()

    assert isinstance(probe, NetworkProbeInterface)
    assert isinstance(probe, MaterialProbeInterface)


def test_no_declared_endpoints_leaves_all_three_unknown_and_tries_nothing() -> None:
    connector = ScriptedEndpointConnector()

    found = measured((), connector)

    assert [(c.material, c.prop, c.value, c.measured_at) for c in found] == [
        ("network", "availability", None, 4.0),
        ("network", "stability", None, 4.0),
        ("network", "reliability", None, 4.0),
    ]
    assert found[0].source.startswith("no endpoints declared for develop, ")
    assert "[estimate.endpoints] names none" in found[0].source
    assert connector.calls == []


def test_offline_never_attempts_a_remote_endpoint() -> None:
    connector = ScriptedEndpointConnector({LOCAL: [0.1]})

    found = measured((("main", (LOCAL, FORGE)),), connector, offline=True)

    assert [c.value for c in found] == [None, None, None]
    assert found[0].source == (
        "not probed: 1 of 2 declared endpoint(s) are not on this machine and the estimate is"
        " offline (pass --online, or set [estimate] offline = false)"
    )
    assert connector.calls == []


def test_a_loopback_endpoint_is_attempted_offline() -> None:
    connector = ScriptedEndpointConnector({LOCAL: [0.1]})

    availability, stability, reliability = measured((("main", (LOCAL,)),), connector, offline=True)

    assert (availability.value, stability.value, reliability.value) == (1.0, 1.0, 1.0)
    assert connector.calls == [(LOCAL, 2.0)] * 3


def test_an_endpoint_declared_by_two_stages_is_sampled_once_in_path_order() -> None:
    connector = ScriptedEndpointConnector({LOCAL: [0.1], FORGE: [0.1]})

    measured((("main", (FORGE, LOCAL)), ("develop", (LOCAL,))), connector, samples=1)

    assert [endpoint for endpoint, _ in connector.calls] == [LOCAL, FORGE]


def test_a_stage_off_the_path_is_not_probed() -> None:
    connector = ScriptedEndpointConnector({LOCAL: [0.1]})

    measured((("install", (FORGE,)), ("main", (LOCAL,))), connector, samples=1)

    assert [endpoint for endpoint, _ in connector.calls] == [LOCAL]


def test_availability_loss_and_steadiness_come_from_the_samples() -> None:
    connector = ScriptedEndpointConnector({LOCAL: [0.1, 0.3, 0.2], FORGE: [None]})

    availability, stability, reliability = measured((("main", (LOCAL, FORGE)),), connector)

    assert availability.value == 0.5
    assert availability.source == (
        f"1 of 2 declared endpoint(s) answered: {LOCAL} 3/3, {FORGE} 0/3"
    )
    assert reliability.value == 0.5
    assert reliability.source == "3 of 6 attempt(s) answered, loss 50%"
    assert stability.value == pytest.approx(0.5918)
    assert stability.source == (
        f"latency steadiness over 3 sample(s) each: worst coefficient of variation 0.408 at {LOCAL}"
    )


def test_the_worst_endpoint_sets_the_steadiness() -> None:
    connector = ScriptedEndpointConnector({LOCAL: [0.2], FORGE: [0.1, 0.3, 0.2]})

    _, stability, _ = measured((("main", (LOCAL, FORGE)),), connector)

    assert stability.value == pytest.approx(0.5918)
    assert stability.source.endswith(f"at {FORGE}")


def test_answers_that_take_no_time_are_steady() -> None:
    _, stability, _ = measured((("main", (LOCAL,)),), ScriptedEndpointConnector({LOCAL: [0.0]}))

    assert stability.value == 1.0


def test_nothing_answering_is_a_shortfall_with_no_variance() -> None:
    availability, stability, reliability = measured(
        (("main", (LOCAL,)),), ScriptedEndpointConnector()
    )

    assert (availability.value, reliability.value, stability.value) == (0.0, 0.0, None)
    assert stability.source == "no endpoint answered, so latency has no variance to measure"


def test_one_answer_is_not_a_series() -> None:
    connector = ScriptedEndpointConnector({LOCAL: [0.1, None, None]})

    _, stability, _ = measured((("main", (LOCAL,)),), connector)

    assert stability.value is None
    assert stability.source == (
        f"latency variance needs two answers from each endpoint; {LOCAL} gave 1 of 3"
    )


def test_the_endpoints_are_configuration(tmp_path: Path) -> None:
    (tmp_path / ".vibey-gh.toml").write_text(
        "[estimate]\nnetwork_samples = 5\nnetwork_timeout_s = 2\n"
        f'[estimate.endpoints]\nmain = ["{LOCAL}"]\n',
        encoding="utf-8",
    )
    config = InfrastructureGhConfig.load_config(tmp_path).estimate
    connector = ScriptedEndpointConnector({LOCAL: [0.1]})

    probe = NetworkProbe.from_config(config, STAGES, connector=connector)
    probe.measure(Pipeline().path("main", "main"), offline=False, at=1.0)

    assert config.endpoints == (("main", (LOCAL,)),)
    assert connector.calls == [(LOCAL, 2.0)] * 5
    assert EstimateConfig().endpoints == ()
    assert (EstimateConfig().network_samples, EstimateConfig().network_timeout_s) == (3, 5.0)


@pytest.mark.parametrize(
    ("endpoints", "message"),
    [
        ((("elsewhere", (LOCAL,)),), r"stage\(s\) the pipeline never reaches: \['elsewhere'\]"),
        ((("main", ("tcp://nohost",)),), r"main: 'tcp://nohost' is not tcp://host:port"),
    ],
)
def test_an_endpoint_that_cannot_be_probed_is_refused_by_name(
    endpoints: tuple[tuple[str, tuple[str, ...]], ...], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        NetworkProbe.from_config(EstimateConfig(endpoints=endpoints), STAGES)


@pytest.mark.parametrize(
    ("table", "error", "message"),
    [
        ({"endpoints": "x"}, TypeError, "estimate.endpoints must be a table"),
        ({"endpoints": {"main": "x"}}, TypeError, "estimate.endpoints must be a table"),
        ({"endpoints": {"main": []}}, ValueError, "main must be a non-empty list"),
        ({"endpoints": {"main": [" "]}}, ValueError, "main must be a non-empty list"),
        ({"endpoints": {"": [LOCAL]}}, ValueError, "entries must be non-empty"),
        ({"network_samples": 0}, ValueError, "at least 1"),
        ({"network_samples": True}, ValueError, "at least 1"),
        ({"network_timeout_s": 0}, ValueError, "positive number of seconds"),
    ],
)
def test_malformed_network_configuration_is_refused(
    table: dict[str, object], error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        EstimateConfig.from_table(table)
