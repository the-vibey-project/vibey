# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A local-stack factory that answers from memory."""

from __future__ import annotations

from vibey.application.engine.services.interfaces.local_stack_factory_interface import (
    LocalStackFactoryInterface,
)
from vibey.application.engine.services.interfaces.local_stack_installer_interface import (
    LocalStackInstallerInterface,
)
from vibey.domain.engine.models.dependency_report import DependencyReport
from vibey.domain.engine.models.dependency_state import DependencyState
from vibey.domain.engine.models.host_os import HostOs
from vibey.domain.engine.models.local_stack_report import LocalStackReport
from vibey.domain.engine.services.dependency_spec import DependencySpec


class _FakeInstaller(LocalStackInstallerInterface):
    def __init__(self, factory: FakeLocalStackFactory, specs: tuple[DependencySpec, ...]) -> None:
        self._factory = factory
        self._specs = specs

    def check(self) -> LocalStackReport:
        self._factory.checks += 1
        return self._report()

    def install(self) -> LocalStackReport:
        self._factory.installs += 1
        return self._report()

    def _report(self) -> LocalStackReport:
        reports = tuple(
            DependencyReport(
                s.key,
                self._factory.states.get(s.key, DependencyState.READY),
                f"{s.title}: {self._factory.states.get(s.key, DependencyState.READY)}",
                fix="" if s.key not in self._factory.states else f"vibey install --only {s.key}",
            )
            for s in self._specs
        )
        return LocalStackReport(host_label=self._factory.host_label(), reports=reports)


class FakeLocalStackFactory(LocalStackFactoryInterface):
    """`states` names the keys that are not ready; everything else is."""

    def __init__(
        self,
        host: HostOs | None = HostOs.ARCH,
        *,
        states: dict[str, DependencyState] | None = None,
        label: str = "Arch Linux",
        blocked: str | None = None,
        refusal: str | None = None,
    ) -> None:
        self._host = host
        self._label = label
        self._blocked = blocked
        self._refusal = refusal
        self.states = states or {}
        self.models: list[str] = []
        self.built: list[tuple[str, ...]] = []
        self.checks = 0
        self.installs = 0

    def host(self) -> HostOs | None:
        return self._host

    def host_label(self) -> str:
        return self._label

    def precondition(self) -> str | None:
        return self._blocked

    def build(
        self, specs: tuple[DependencySpec, ...], *, model: str
    ) -> LocalStackInstallerInterface:
        if self._refusal is not None:
            raise ValueError(self._refusal)
        self.built.append(tuple(s.key for s in specs))
        self.models.append(model)
        return _FakeInstaller(self, specs)
