# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Drift gate: every SDK endpoint must have a generated ``codexloop api`` command."""

from __future__ import annotations

import json
from importlib import resources

from vibey.bootstrap.codexloop.services.bootstrap import Bootstrap
from vibey.infrastructure.codexloop.controllers.endpoint_spec import EndpointSpec
from vibey.infrastructure.codexloop.controllers.registry_support import RegistrySupport


def _load_baseline() -> dict[str, object]:
    pkg = resources.files("vibey.infrastructure.codexloop.api")
    text = pkg.joinpath("api_baseline.json").read_text(encoding="utf-8")
    return json.loads(text)


def test_discovered_count_matches_committed_baseline() -> None:
    baseline = _load_baseline()
    discovered = EndpointSpec.discover_surface()
    assert len(discovered) == baseline["method_count"]
    assert {m.path for m in discovered} == set(baseline["methods"])  # type: ignore[arg-type]


def test_local_helpers_are_explicitly_enumerated() -> None:
    discovered = {m.path for m in EndpointSpec.discover_surface() if m.is_local_helper}
    assert discovered == set(EndpointSpec.LOCAL_HELPER_PATHS)
    baseline = _load_baseline()
    assert discovered == set(baseline["local_helpers"])  # type: ignore[arg-type]


def test_every_discovered_method_is_registered_on_the_cli() -> None:
    Bootstrap.build_api_typer_app()
    discovered = {m.path for m in EndpointSpec.discover_surface()}
    assert discovered == RegistrySupport.REGISTERED_COMMAND_PATHS


def test_hiding_one_method_from_registry_fails_drift_gate() -> None:
    Bootstrap.build_api_typer_app()
    discovered = {m.path for m in EndpointSpec.discover_surface()}
    hidden = RegistrySupport.REGISTERED_COMMAND_PATHS - {"models.list"}
    assert discovered - hidden == {"models.list"}
