# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.models.host_os import HostOs
from vibey.domain.engine.models.host_recipe import HostRecipe
from vibey.domain.engine.models.installer_kind import InstallerKind
from vibey.domain.engine.services.interfaces.dependency_spec_interface import (
    DependencySpecInterface,
)


@dataclass(frozen=True, slots=True)
class DependencySpec(DependencySpecInterface):
    key: str
    title: str
    group: str
    default: bool
    installer: InstallerKind
    arch: HostRecipe | None = None
    macos: HostRecipe | None = None
    requires: tuple[str, ...] = ()
    note: str = ""
    fedora: HostRecipe | None = None

    def recipe(self, host: HostOs | None) -> HostRecipe | None:
        if host is None:
            return None
        if host == HostOs.ARCH:
            return self.arch
        if host == HostOs.FEDORA:
            return self.fedora
        return self.macos
