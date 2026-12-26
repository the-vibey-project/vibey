# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which installer serves each catalogue entry, on this host (#681).

A composition root: the catalogue says what each dependency is (`InstallerKind`), this picks the
adapter. Building it, and building an installer, runs no command.
"""

from __future__ import annotations

import os
import urllib.request
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from vibey.application.engine.services.interfaces.dependency_installer_interface import (
    DependencyInstallerInterface,
)
from vibey.application.engine.services.interfaces.local_stack_installer_interface import (
    LocalStackInstallerInterface,
)
from vibey.application.engine.services.local_stack_installer import LocalStackInstaller
from vibey.bootstrap.engine.services.interfaces.local_stack_composition_interface import (
    LocalStackCompositionInterface,
)
from vibey.domain.engine.models.host_os import HostOs
from vibey.domain.engine.models.installer_kind import InstallerKind
from vibey.domain.engine.services.dependency_spec import DependencySpec
from vibey.infrastructure.engine.models.ollama_pull import OllamaPull
from vibey.infrastructure.engine.services.catalogue_package_installer import (
    CataloguePackageInstaller,
)
from vibey.infrastructure.engine.services.host_package_runner import HostPackageRunner
from vibey.infrastructure.engine.services.host_service_runner import HostServiceRunner
from vibey.infrastructure.engine.services.interfaces.host_package_runner_interface import (
    HostPackageRunnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_service_like_interface import (
    LocalServiceLikeInterface,
)
from vibey.infrastructure.engine.services.interfaces.subprocess_command_executor_interface import (
    SubprocessCommandExecutorInterface,
)
from vibey.infrastructure.engine.services.local_service_installer import LocalServiceInstaller
from vibey.infrastructure.engine.services.ollama_model_installer import OllamaModelInstaller
from vibey.infrastructure.engine.services.ollama_model_puller import OllamaModelPuller
from vibey.infrastructure.engine.services.ollama_models import OllamaModels
from vibey.infrastructure.engine.services.postgres_local_service import PostgresLocalService
from vibey.infrastructure.engine.services.subprocess_command_executor import (
    SubprocessCommandExecutor,
)


class LocalStackComposition(LocalStackCompositionInterface):
    """The executor, the os-release path, the environment, PostgreSQL's service, the package
    runner, the HTTP opener and where progress is said are seams: tests hand in doubles."""

    def __init__(
        self,
        *,
        executor: SubprocessCommandExecutorInterface | None = None,
        os_release_path: Path = Path("/etc/os-release"),
        environ: Mapping[str, str] | None = None,
        postgres: LocalServiceLikeInterface | None = None,
        packages: HostPackageRunnerInterface | None = None,
        opener: Callable[..., Any] = urllib.request.urlopen,
        say: Callable[[str], None] = print,
    ) -> None:
        self._executor = executor or SubprocessCommandExecutor()
        self._environ: Mapping[str, str] = os.environ if environ is None else environ
        self._packages: HostPackageRunnerInterface = packages or HostPackageRunner.for_this_host(
            self._executor, os_release_path=os_release_path, environ=self._environ
        )
        self._services = HostServiceRunner(self._packages, self._executor)
        self._postgres: LocalServiceLikeInterface = postgres or PostgresLocalService()
        self._opener = opener
        self._say = say

    def host(self) -> HostOs | None:
        return self._packages.host()

    def host_label(self) -> str:
        return self._packages.host_label()

    def precondition(self) -> str | None:
        return self._packages.precondition()

    def build(
        self, specs: tuple[DependencySpec, ...], *, model: str
    ) -> LocalStackInstallerInterface:
        installers = {spec.key: self._installer(spec, model) for spec in specs}
        return LocalStackInstaller(specs, installers, host_label=self.host_label())

    def _installer(self, spec: DependencySpec, model: str) -> DependencyInstallerInterface:
        if spec.installer == InstallerKind.POSTGRES:
            return LocalServiceInstaller(spec.key, spec.title, self._postgres)
        if spec.installer == InstallerKind.MODEL:
            url = self._environ.get(OllamaPull.OLLAMA_URL_ENV) or OllamaModels.DEFAULT_OLLAMA_URL
            return OllamaModelInstaller(
                spec.key,
                model,
                OllamaModels(url, opener=self._opener),
                OllamaModelPuller(url, opener=self._opener),
                say=self._say,
            )
        return CataloguePackageInstaller(spec, self.host(), self._packages, self._services)
