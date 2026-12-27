# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

type TomlTable = dict[str, Any]  # Any: what tomllib.loads returns; each reader checks its values


@dataclass(frozen=True)
class EstimateConfig:
    """`[estimate]`: what `vibey-gh estimate` reads, and what each stage requires (#134).

    Every key has a default that reproduces the shipped behaviour, so an adopter writes
    only what differs (ADR-0018):

    - `offline` (true): the command never leaves this machine. It reads the machine's own
      memory, and the model runner only when the runner is on this machine; everything
      else stays `unknown` rather than being probed over the network.
    - `model` (empty): the local model the fit coordinates are measured against. Empty
      means `[pr_automation.fallback] model`, the model the local lane actually runs.
    - `stages` (empty): the pipeline, in order. Empty means the nine stages
      `vibey.infrastructure.gh.services.feasibility` declares, install through main-validation.
    - `requirements`: per stage, `"material.property" = minimum` on the 0..1 scale where
      1 is peak. A stage named here REPLACES that stage's default vector outright, so the
      file says exactly what the stage needs rather than a delta to be merged in one's
      head. Held as `(stage, ((coordinate, minimum), ...))` so the config stays frozen.
    - `report_first` (["agency"]): materials whose shortfalls lead the report. Agency is
      the common killer -- a run that cannot merge is infeasible however healthy the
      hardware -- so it is first by default.
    - `merge_stages` ({develop = "integration", main = "release"}) and
      `required_token_scopes` (empty): what the agency probe asks the forge.
    - `[estimate.phi]`: `min_graded_runs` (30), `min_varied` (8) and `ridge` (1.0): when a
      fitted duration dilation is trusted (ADR gh/0005).
    - `push_stages` (["feature-branch"]) and `write_stages` (["install"]): stages whose agency
      is the right to push a branch, and to write this checkout.
    - `hardware_window` (32) and `hardware_minimum` (3): the samples the hardware series
      judges, and the fewest it will judge.
    - `endpoints` (empty): per stage, the endpoints the network probe samples; empty leaves
      the network unknown.
    - `network_samples` (3) and `network_timeout_s` (5.0): attempts per endpoint, and
      seconds each may take.
    - `pins` (empty): `distribution = "version"` pairs the software probe compares with what
      is installed; a pin is exact.
    - `locked_pins` (empty) and `pin_lock` ("uv.lock"): distributions whose pin is whatever
      the lockfile resolved, so a version is written once, in the lock.

    Only the SHAPE is checked here. Whether `agency` is a material and `develop` a stage
    is `vibey.infrastructure.gh.services.feasibility`'s vocabulary, and it is checked there, where the words are
    defined, rather than copied into a second list that could drift from them.
    """

    offline: bool = True
    model: str = ""
    stages: tuple[str, ...] = ()
    requirements: tuple[tuple[str, tuple[tuple[str, float], ...]], ...] = ()
    report_first: tuple[str, ...] = ("agency",)
    # Continuous delivery forecast outputs.  They are repository-relative by default so
    # the append-only history and the human page can travel with the code that produced
    # them.  A repository may point them at an archival mount or disable the writer at the
    # CLI without changing the calculus.
    forecast_ledger: str = ".vibey/delivery-estimates.jsonl"
    forecast_report: str = "docs/estimate.md"
    forecast_billing_ledger: str = ".vibey/billing-ledger.jsonl"
    # Billing totals stay on the machine that holds the billing ledger (#1560): the recorded
    # forecast, its report and its summary carry none unless this is turned on.
    forecast_publish_billing: bool = False
    prediction_ledger: str = ".vibey/feasibility-predictions.jsonl"
    forecast_phi_floor: float = 0.1
    forecast_phi_epsilon: float = 0.01
    forecast_phi_exponent: float = 1.0
    forecast_phi_unknown_factor: float = 1.0
    forecast_size_weights: tuple[tuple[str, float], ...] = (
        ("xs", 0.5),
        ("s", 1.0),
        ("m", 3.0),
        ("l", 6.0),
        ("xl", 12.0),
    )
    # [estimate.merge_stages]: stage = "integration" | "release" -- the branch a stage merges
    # into ([branches]). The defaults are the shipped stages' own summaries (feasibility.py).
    merge_stages: tuple[tuple[str, str], ...] = (("develop", "integration"), ("main", "release"))
    # Scopes the calling token must hold; empty requires none.
    required_token_scopes: tuple[str, ...] = ()
    # [estimate.phi]: the graded runs before a fitted φ is trusted (the operator's N), the
    # runs a material must vary in to earn an exponent, and the pull toward the pooled one.
    phi_min_graded_runs: int = 30
    phi_min_varied: int = 8
    phi_ridge: float = 1.0
    # Stages that push a branch, and stages that write this checkout.
    push_stages: tuple[str, ...] = ("feature-branch",)
    write_stages: tuple[str, ...] = ("install",)
    # The hardware series: how many journal samples it keeps, and how many it needs to judge.
    hardware_window: int = 32
    hardware_minimum: int = 3
    # [estimate.endpoints]: stage = ["tcp://host:port", "https://host/path", ...]. Empty by
    # default: which endpoints a stage needs is the operator's to declare (#134 question 3).
    endpoints: tuple[tuple[str, tuple[str, ...]], ...] = ()
    network_samples: int = 3
    network_timeout_s: float = 5.0
    # [estimate.pins]: distribution = "exact version". Empty pins nothing, so version drift is
    # unknown.
    pins: tuple[tuple[str, str], ...] = ()
    # Distributions compared with the version `pin_lock` (repository-relative) resolved, so
    # the version is not copied here.
    locked_pins: tuple[str, ...] = ()
    pin_lock: str = "uv.lock"

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        InfrastructureGhConfig._unique_nonempty("estimate.stages", self.stages)
        InfrastructureGhConfig._unique_nonempty("estimate.report_first", self.report_first)
        InfrastructureGhConfig._unique_nonempty(
            "estimate.requirements", tuple(stage for stage, _ in self.requirements)
        )
        for stage, needs in self.requirements:
            for coordinate, minimum in needs:
                material, dot, prop = coordinate.partition(".")
                if not material or not dot or not prop or "." in prop:
                    raise ValueError(
                        f"estimate.requirements.{stage}: {coordinate!r} is not 'material.property'"
                    )
                if isinstance(minimum, bool) or not isinstance(minimum, int | float):
                    invalid_minimum = True
                else:
                    invalid_minimum = not math.isfinite(minimum) or not 0.0 <= minimum <= 1.0
                if invalid_minimum:
                    raise ValueError(
                        f"estimate.requirements.{stage}.{coordinate} must be a number from"
                        f" 0 to 1, where 1 is peak: {minimum!r}"
                    )
        if not self.forecast_ledger.strip() or not self.forecast_report.strip():
            raise ValueError("estimate.forecast ledger and report paths must be non-empty")
        if not self.forecast_billing_ledger.strip():
            raise ValueError("estimate.forecast billing ledger path must be non-empty")
        if not isinstance(self.forecast_publish_billing, bool):
            raise ValueError("estimate.forecast publish_billing must be true or false")
        if not self.prediction_ledger.strip():
            raise ValueError("estimate.forecast predictions path must be non-empty")
        floor = InfrastructureGhConfig._finite_forecast_number(
            "estimate.forecast_phi_floor", self.forecast_phi_floor
        )
        epsilon = InfrastructureGhConfig._finite_forecast_number(
            "estimate.forecast_phi_epsilon", self.forecast_phi_epsilon
        )
        exponent = InfrastructureGhConfig._finite_forecast_number(
            "estimate.forecast_phi_exponent", self.forecast_phi_exponent
        )
        unknown_factor = InfrastructureGhConfig._finite_forecast_number(
            "estimate.forecast_phi_unknown_factor", self.forecast_phi_unknown_factor
        )
        if not 0.0 <= floor < 1.0:
            raise ValueError("estimate.forecast_phi_floor must be at least 0 and below 1")
        if epsilon <= 0:
            raise ValueError("estimate.forecast_phi_epsilon must be positive")
        if exponent <= 0:
            raise ValueError("estimate.forecast_phi_exponent must be positive")
        if unknown_factor < 1.0:
            raise ValueError("estimate.forecast_phi_unknown_factor must be at least 1")
        labels = tuple(label for label, _ in self.forecast_size_weights)
        InfrastructureGhConfig._unique_nonempty("estimate.forecast_size_weights", labels)
        if any(
            InfrastructureGhConfig._finite_forecast_number("estimate.forecast_size_weights", value)
            <= 0
            for _, value in self.forecast_size_weights
        ):
            raise ValueError("estimate.forecast_size_weights values must be positive")
        InfrastructureGhConfig._unique_nonempty(
            "estimate.merge_stages", tuple(stage for stage, _ in self.merge_stages)
        )
        for stage, role in self.merge_stages:
            if role not in ("integration", "release"):
                raise ValueError(
                    f"estimate.merge_stages.{stage} must be 'integration' or 'release': {role!r}"
                )
        InfrastructureGhConfig._unique_nonempty(
            "estimate.required_token_scopes", self.required_token_scopes
        )
        for name in ("phi_min_graded_runs", "phi_min_varied"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"estimate.{name} must be a whole number of at least 1: {value!r}")
        ridge = InfrastructureGhConfig._finite_forecast_number("estimate.phi.ridge", self.phi_ridge)
        if ridge <= 0:
            raise ValueError("estimate.phi.ridge must be a positive number")
        InfrastructureGhConfig._unique_nonempty("estimate.push_stages", self.push_stages)
        InfrastructureGhConfig._unique_nonempty("estimate.write_stages", self.write_stages)
        for name in ("hardware_window", "hardware_minimum"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"estimate.{name} must be a whole number of at least 1: {value!r}")
        if self.hardware_minimum > self.hardware_window:
            raise ValueError("estimate.hardware_minimum must not exceed estimate.hardware_window")
        InfrastructureGhConfig._unique_nonempty(
            "estimate.endpoints", tuple(stage for stage, _ in self.endpoints)
        )
        for stage, declared in self.endpoints:
            if not declared or any(not isinstance(e, str) or not e.strip() for e in declared):
                raise ValueError(
                    f"estimate.endpoints.{stage} must be a non-empty list of endpoint strings"
                )
        samples = self.network_samples
        if isinstance(samples, bool) or not isinstance(samples, int) or samples < 1:
            raise ValueError(
                f"estimate.network_samples must be a whole number of at least 1: {samples!r}"
            )
        timeout = InfrastructureGhConfig._finite_forecast_number(
            "estimate.network_timeout_s", self.network_timeout_s
        )
        if timeout <= 0:
            raise ValueError("estimate.network_timeout_s must be a positive number of seconds")
        InfrastructureGhConfig._unique_nonempty("estimate.pins", tuple(n for n, _ in self.pins))
        for name, version in self.pins:
            if not isinstance(version, str) or not version.strip():
                raise ValueError(
                    f"estimate.pins.{name} must be a non-empty version string: {version!r}"
                )
        InfrastructureGhConfig._unique_nonempty("estimate.locked_pins", self.locked_pins)
        twice = sorted(set(self.locked_pins) & {name for name, _ in self.pins})
        if twice:
            raise ValueError(
                f"estimate.locked_pins and estimate.pins both name {twice}: declare each once"
            )
        if not self.pin_lock.strip():
            raise ValueError("estimate.pin_lock must be a non-empty path")

    @classmethod
    def from_table(cls, section: TomlTable) -> EstimateConfig:
        """`[estimate]` as TOML hands it over, with each stage's table frozen."""
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        raw = section.get("requirements", {})
        if not isinstance(raw, dict) or not all(isinstance(v, dict) for v in raw.values()):
            raise ValueError(
                "estimate.requirements must be a table of stage tables, e.g."
                ' [estimate.requirements.main] "agency.availability" = 1.0'
            )
        forecast = section.get("forecast", {})
        if not isinstance(forecast, dict):
            raise TypeError("estimate.forecast must be a table")
        weights = forecast.get(
            "size_weights",
            {"xs": 0.5, "s": 1.0, "m": 3.0, "l": 6.0, "xl": 12.0},
        )
        if not isinstance(weights, dict):
            raise TypeError("estimate.forecast.size_weights must be a table of label = weight")
        merge_stages = section.get("merge_stages", {"develop": "integration", "main": "release"})
        if not isinstance(merge_stages, dict):
            raise TypeError(
                'estimate.merge_stages must be a table of stage = "integration" | "release"'
            )
        endpoints = section.get("endpoints", {})
        if not isinstance(endpoints, dict) or not all(
            isinstance(declared, list) for declared in endpoints.values()
        ):
            raise TypeError(
                'estimate.endpoints must be a table of stage = ["tcp://host:port", ...]'
            )
        phi = section.get("phi", {})
        if not isinstance(phi, dict):
            raise TypeError("estimate.phi must be a table")
        pins = section.get("pins", {})
        if not isinstance(pins, dict):
            raise TypeError('estimate.pins must be a table of distribution = "version"')
        locked_pins = section.get("locked_pins", [])
        if not isinstance(locked_pins, list) or not all(isinstance(n, str) for n in locked_pins):
            raise TypeError("estimate.locked_pins must be a list of distribution names")
        return cls(
            offline=bool(section.get("offline", True)),
            model=str(section.get("model", "")),
            stages=tuple(section.get("stages", ())),
            requirements=tuple((stage, tuple(needs.items())) for stage, needs in raw.items()),
            report_first=tuple(section.get("report_first", cls.report_first)),
            forecast_ledger=str(forecast.get("ledger", ".vibey/delivery-estimates.jsonl")),
            forecast_report=str(forecast.get("report", "docs/estimate.md")),
            forecast_billing_ledger=str(
                forecast.get("billing_ledger", ".vibey/billing-ledger.jsonl")
            ),
            forecast_publish_billing=forecast.get("publish_billing", False),
            prediction_ledger=str(
                forecast.get("predictions", ".vibey/feasibility-predictions.jsonl")
            ),
            forecast_phi_floor=InfrastructureGhConfig._finite_forecast_number(
                "estimate.forecast.phi_floor", forecast.get("phi_floor", 0.1)
            ),
            forecast_phi_epsilon=InfrastructureGhConfig._finite_forecast_number(
                "estimate.forecast.phi_epsilon", forecast.get("phi_epsilon", 0.01)
            ),
            forecast_phi_exponent=InfrastructureGhConfig._finite_forecast_number(
                "estimate.forecast.phi_exponent", forecast.get("phi_exponent", 1.0)
            ),
            forecast_phi_unknown_factor=InfrastructureGhConfig._finite_forecast_number(
                "estimate.forecast.unknown_factor", forecast.get("unknown_factor", 1.0)
            ),
            forecast_size_weights=tuple(
                (
                    str(label),
                    InfrastructureGhConfig._finite_forecast_number(
                        f"estimate.forecast.size_weights.{label}", value
                    ),
                )
                for label, value in weights.items()
            ),
            merge_stages=tuple((str(stage), role) for stage, role in merge_stages.items()),
            required_token_scopes=tuple(section.get("required_token_scopes", ())),
            phi_min_graded_runs=phi.get("min_graded_runs", 30),
            phi_min_varied=phi.get("min_varied", 8),
            phi_ridge=phi.get("ridge", 1.0),
            push_stages=tuple(section.get("push_stages", cls.push_stages)),
            write_stages=tuple(section.get("write_stages", cls.write_stages)),
            hardware_window=section.get("hardware_window", 32),
            hardware_minimum=section.get("hardware_minimum", 3),
            endpoints=tuple((str(stage), tuple(declared)) for stage, declared in endpoints.items()),
            network_samples=section.get("network_samples", 3),
            network_timeout_s=InfrastructureGhConfig._finite_forecast_number(
                "estimate.network_timeout_s", section.get("network_timeout_s", 5.0)
            ),
            pins=tuple((str(name), version) for name, version in pins.items()),
            locked_pins=tuple(locked_pins),
            pin_lock=str(section.get("pin_lock", "uv.lock")),
        )
