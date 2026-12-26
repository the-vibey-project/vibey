# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The port the CLI builds the local stack through (#681): which host this is, and an
installer for the catalogue entries chosen for it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.local_stack_installer_interface import (
        LocalStackInstallerInterface,
    )
    from vibey.domain.engine.models.host_os import HostOs


@runtime_checkable
class LocalStackFactoryInterface(Protocol):
    def host(self) -> HostOs | None:
        """The default OS this is, or None."""
        ...

    def host_label(self) -> str:
        """The operating system, said for a person."""
        ...

    def precondition(self) -> str | None:
        """Why nothing can be installed here, or None."""
        ...

    def build(self, specs: tuple[Any, ...], *, model: str) -> LocalStackInstallerInterface:
        """An installer for the catalogue entries `specs`, in that order. Runs nothing."""
        ...
