# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.host_os import HostOs
    from vibey.domain.engine.models.host_recipe import HostRecipe
    from vibey.domain.engine.models.installer_kind import InstallerKind


@runtime_checkable
class DependencySpecInterface(Protocol):
    key: str

    title: str

    group: str

    default: bool

    installer: InstallerKind

    arch: HostRecipe | None

    fedora: HostRecipe | None

    macos: HostRecipe | None

    requires: tuple[str, ...]

    note: str

    def recipe(self, host: HostOs | None) -> HostRecipe | None: ...
