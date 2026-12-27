# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.host_os import HostOs
    from vibey.domain.engine.models.package_spec import PackageSpec
    from vibey.infrastructure.engine.models.step_outcome import StepOutcome


@runtime_checkable
class HostPackageRunnerInterface(Protocol):
    def host(self) -> HostOs | None: ...

    def host_label(self) -> str: ...

    @property
    def user(self) -> str: ...

    def precondition(self) -> str | None: ...

    def privileged(self, argv: tuple[str, ...]) -> tuple[str, ...] | None: ...

    def is_installed(self, spec: PackageSpec) -> bool: ...

    def ensure(self, spec: PackageSpec) -> StepOutcome: ...
