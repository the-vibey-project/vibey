# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.models.package_spec import PackageSpec
from vibey.domain.engine.models.probe_spec import ProbeSpec
from vibey.domain.engine.models.service_spec import ServiceSpec


@dataclass(frozen=True, slots=True)
class HostRecipe:
    package: PackageSpec
    service: ServiceSpec | None = None
    probe: ProbeSpec | None = None
    post_install: tuple[tuple[str, ...], ...] = ()
    hint: str = ""
