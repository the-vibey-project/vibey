# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.interfaces.forge_class_interface import ForgeClassInterface


@dataclass(frozen=True)
class ForgeClass(ForgeClassInterface):
    """One artifact class: its forge-neutral name, GitHub's name for it, and how it is walked."""

    name: str
    native_class: str
    endpoint: str
    id_field: str = "id"
    since: bool = False
    cursor: bool = False
    # Dotted paths into the forge's JSON whose values never reach a record (7.c).
    redact: tuple[str, ...] = ()

    @classmethod
    def named(cls, name: str) -> ForgeClass:
        from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot

        for spec in ForgeSnapshot.classes():
            if spec.name == name:
                return spec
        supported = ", ".join(spec.name for spec in ForgeSnapshot.classes())
        raise ValueError(f"unknown artifact class {name!r}; supported: {supported}")
