# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""This repository's `[estimate]` declarations can actually be measured (#134).

A pin the lock does not resolve, or an endpoint the probe cannot attempt, would leave a
coordinate unknown for a typo's sake; this says so where the typo is made.
"""

from __future__ import annotations

from pathlib import Path

from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.lockfile_versions import LockfileVersions
from vibey.infrastructure.gh.services.network_probe import NetworkProbe
from vibey.infrastructure.gh.services.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[2]


def test_every_locked_pin_is_resolved_by_the_lock() -> None:
    estimate = InfrastructureGhConfig.load_config(ROOT).estimate
    reader = LockfileVersions()
    locked = reader.read(ROOT / estimate.pin_lock)

    assert estimate.locked_pins
    assert [n for n in estimate.locked_pins if reader.normalise(n) not in locked] == []


def test_every_endpoint_names_a_stage_and_can_be_attempted() -> None:
    estimate = InfrastructureGhConfig.load_config(ROOT).estimate

    assert estimate.endpoints
    NetworkProbe.from_config(estimate, Pipeline.from_config(estimate).names)
