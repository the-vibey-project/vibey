# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The network material, sampled at the endpoints `[estimate.endpoints]` declares (#799, #134).

No endpoint is declared by default, and nothing here names a host: which endpoints a stage
needs is the operator's to say. Each endpoint of each stage on the path is attempted
`samples` times. Availability is the share of endpoints that answered, reliability the share
of attempts that did, and stability the latency steadiness of the worst answering endpoint.
Offline, nothing is attempted while any wanted endpoint is off this machine.
"""

from __future__ import annotations

import statistics
from collections.abc import Sequence
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.services.endpoint_connector import EndpointConnector
from vibey.infrastructure.gh.services.interfaces.network_probe_interface import (
    NetworkProbeInterface,
)
from vibey.infrastructure.gh.services.operation_estimator import OperationEstimator

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
    from vibey.infrastructure.gh.services.interfaces.endpoint_connector_interface import (
        EndpointConnectorInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.stage_interface import StageInterface


class NetworkProbe(NetworkProbeInterface):
    """Samples the declared endpoints. Construction attempts nothing."""

    def __init__(
        self,
        endpoints: Sequence[tuple[str, Sequence[str]]] = (),
        *,
        connector: EndpointConnectorInterface | None = None,
        samples: int = 3,
        timeout_s: float = 5.0,
    ) -> None:
        self._endpoints = {stage: tuple(declared) for stage, declared in endpoints}
        self._connector = EndpointConnector() if connector is None else connector
        self._samples = samples
        self._timeout_s = timeout_s

    @classmethod
    def from_config(
        cls,
        config: EstimateConfig,
        stage_names: Sequence[str],
        *,
        connector: EndpointConnectorInterface | None = None,
    ) -> NetworkProbe:
        """The probe `[estimate]` describes; a `ValueError` names a stage the pipeline never
        reaches, or an endpoint that cannot be attempted."""
        stray = sorted({stage for stage, _ in config.endpoints} - set(stage_names))
        if stray:
            raise ValueError(
                f"[estimate.endpoints] names stage(s) the pipeline never reaches: {stray}"
            )
        for stage, declared in config.endpoints:
            for endpoint in declared:
                if EndpointConnector.parse(endpoint) is None:
                    raise ValueError(
                        f"[estimate.endpoints] {stage}: {endpoint!r} is not tcp://host:port,"
                        " http://host[:port][/path] or https://host[:port][/path]"
                    )
        return cls(
            config.endpoints,
            connector=connector,
            samples=config.network_samples,
            timeout_s=config.network_timeout_s,
        )

    def measure(
        self, stages: Sequence[StageInterface], *, offline: bool, at: float
    ) -> tuple[Coordinate, Coordinate, Coordinate]:
        """Availability, stability and reliability, in that order."""
        wanted = tuple(
            dict.fromkeys(
                endpoint for stage in stages for endpoint in self._endpoints.get(stage.name, ())
            )
        )
        if not wanted:
            return self._unread(
                f"no endpoints declared for {', '.join(s.name for s in stages)}:"
                " [estimate.endpoints] names none, and which endpoints a stage needs is the"
                " operator's to declare",
                at,
            )
        remote = [e for e in wanted if not OperationEstimator.is_local(e)]
        if offline and remote:
            return self._unread(
                f"not probed: {len(remote)} of {len(wanted)} declared endpoint(s) are not on"
                " this machine and the estimate is offline (pass --online, or set [estimate]"
                " offline = false)",
                at,
            )
        answers: dict[str, list[float]] = {}
        for endpoint in wanted:
            attempts = (
                self._connector.attempt(endpoint, timeout_s=self._timeout_s)
                for _ in range(self._samples)
            )
            answers[endpoint] = [seconds for seconds in attempts if seconds is not None]
        reached = sum(bool(a) for a in answers.values())
        answered = sum(len(a) for a in answers.values())
        attempted = len(wanted) * self._samples
        each = ", ".join(f"{e} {len(answers[e])}/{self._samples}" for e in wanted)
        availability = Coordinate(
            "network",
            "availability",
            round(reached / len(wanted), 4),
            f"{reached} of {len(wanted)} declared endpoint(s) answered: {each}",
            at,
        )
        reliability = Coordinate(
            "network",
            "reliability",
            round(answered / attempted, 4),
            f"{answered} of {attempted} attempt(s) answered, loss {1 - answered / attempted:.0%}",
            at,
        )
        return availability, self._stability(answers, at), reliability

    def _stability(self, answers: dict[str, list[float]], at: float) -> Coordinate:
        reached = {endpoint: a for endpoint, a in answers.items() if a}
        value: float | None = None
        short = next((e for e, a in reached.items() if len(a) < 2), None)
        if not reached:
            source = "no endpoint answered, so latency has no variance to measure"
        elif short is not None:
            source = (
                f"latency variance needs two answers from each endpoint; {short} gave"
                f" {len(reached[short])} of {self._samples}"
            )
        else:
            spread = {
                endpoint: statistics.pstdev(a) / statistics.fmean(a) if statistics.fmean(a) else 0.0
                for endpoint, a in reached.items()
            }
            worst = max(spread, key=spread.__getitem__)
            value = round(max(0.0, 1.0 - spread[worst]), 4)
            source = (
                f"latency steadiness over {self._samples} sample(s) each: worst coefficient of"
                f" variation {spread[worst]:.3f} at {worst}"
            )
        return Coordinate("network", "stability", value, source, at)

    @staticmethod
    def _unread(source: str, at: float) -> tuple[Coordinate, Coordinate, Coordinate]:
        return (
            Coordinate("network", "availability", None, source, at),
            Coordinate("network", "stability", None, source, at),
            Coordinate("network", "reliability", None, source, at),
        )
