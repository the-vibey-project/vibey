# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Install any catalogue dependency from its declared recipe, idempotently (#678).

One implementation serves every entry whose installer is `InstallerKind.PACKAGE`: the recipe is
data (ADR-0018, sub-doctrine 12.c), the host package and service runners do the work. A ready
dependency is left alone, so running it again runs only queries and probes.
"""

from __future__ import annotations

from vibey.domain.engine.models.dependency_report import DependencyReport
from vibey.domain.engine.models.dependency_state import DependencyState
from vibey.domain.engine.models.host_os import HostOs
from vibey.domain.engine.models.host_recipe import HostRecipe
from vibey.domain.engine.models.probe_spec import ProbeSpec
from vibey.domain.engine.services.dependency_spec import DependencySpec
from vibey.infrastructure.engine.services.interfaces.catalogue_package_installer_interface import (
    CataloguePackageInstallerInterface,
)
from vibey.infrastructure.engine.services.interfaces.host_package_runner_interface import (
    HostPackageRunnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.host_service_runner_interface import (
    HostServiceRunnerInterface,
)


class CataloguePackageInstaller(CataloguePackageInstallerInterface):
    def __init__(
        self,
        spec: DependencySpec,
        host: HostOs | None,
        packages: HostPackageRunnerInterface,
        services: HostServiceRunnerInterface,
    ) -> None:
        self.key = spec.key
        self._title = spec.title
        self._recipe = spec.recipe(host)
        self._packages = packages
        self._services = services

    def check(self) -> DependencyReport:
        recipe = self._recipe
        if recipe is None:
            return DependencyReport(
                self.key,
                DependencyState.UNSUPPORTED,
                f"{self._title} has no recipe for {self._packages.host_label()}",
            )
        if not self._packages.is_installed(recipe.package):
            return self._not_ready(DependencyState.MISSING, f"{self._title} is not installed")
        if recipe.probe is None:
            return self._ready(f"{self._title} is installed", changed=False)
        if self._services.probe(recipe.probe):
            return self._ready(f"{self._title} is running", changed=False)
        return self._not_ready(
            DependencyState.STOPPED,
            f"{self._title} is installed but `{' '.join(recipe.probe.argv)}` does not answer",
        )

    def install(self) -> DependencyReport:
        report = self.check()
        if report.state == DependencyState.READY:
            return self._ready(f"{report.detail}; nothing to do", changed=False)
        if self._recipe is None:
            return report
        return self._apply(self._recipe)

    def _apply(self, recipe: HostRecipe) -> DependencyReport:
        ensured = self._packages.ensure(recipe.package)
        if not ensured.ok:
            return self._failed(ensured.detail, ensured.changed)
        changed = ensured.changed
        stepped = self._services.run_steps(recipe.post_install)
        changed = changed or stepped.changed
        if not stepped.ok:
            return self._failed(stepped.detail, changed)
        probe = recipe.probe
        if recipe.service is not None and (probe is None or not self._services.probe(probe)):
            started = self._services.start(recipe.service)
            changed = changed or started.changed
            if not started.ok:
                return self._failed(started.detail, changed)
        if probe is None:
            return self._ready(f"{self._title} is installed", changed=changed)
        if not self._services.wait_ready(probe):
            return self._failed(self._silent(probe), changed)
        return self._ready(f"{self._title} is installed and running", changed=changed)

    def _silent(self, probe: ProbeSpec) -> str:
        detail = (
            f"{self._title} did not answer `{' '.join(probe.argv)}` within "
            f"{probe.timeout_seconds:g} s"
        )
        return f"{detail}; {probe.timeout_hint}" if probe.timeout_hint else detail

    def _ready(self, detail: str, *, changed: bool) -> DependencyReport:
        return DependencyReport(self.key, DependencyState.READY, detail, changed=changed)

    def _failed(self, detail: str, changed: bool) -> DependencyReport:
        return self._not_ready(DependencyState.FAILED, detail, changed=changed)

    def _not_ready(
        self, state: DependencyState, detail: str, *, changed: bool = False
    ) -> DependencyReport:
        return DependencyReport(
            self.key, state, detail, changed=changed, fix=f"vibey install --only {self.key}"
        )
