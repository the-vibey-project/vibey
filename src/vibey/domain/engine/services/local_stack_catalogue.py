# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Iterable, Mapping

from vibey.domain.engine.models.host_os import HostOs
from vibey.domain.engine.models.unknown_dependency import UnknownDependency
from vibey.domain.engine.services.dependency_spec import DependencySpec
from vibey.domain.engine.services.interfaces.local_stack_catalogue_interface import (
    LocalStackCatalogueInterface,
)
from vibey.domain.engine.services.local_stack import LocalStack


class LocalStackCatalogue(LocalStackCatalogueInterface):
    def __init__(self, entries: tuple[DependencySpec, ...] | None = None):
        if entries is None:
            entries = LocalStack._catalogue_entries()
        self._entries: tuple[DependencySpec, ...] = entries
        self._key_index: Mapping[str, int] = {}
        self._group_index: Mapping[str, int] = {}
        for i, entry in enumerate(entries):
            if entry.key in self._key_index:
                raise ValueError(f"duplicate key '{entry.key}' in catalogue")
            self._key_index[entry.key] = i
            if entry.group not in self._group_index:
                self._group_index[entry.group] = i
            # forward requires check
            for req in entry.requires:
                if req not in self._key_index or self._key_index[req] > i:
                    raise ValueError(f"{entry.key} requires unknown or forward dependency '{req}'")

    def entries(self) -> tuple[DependencySpec, ...]:
        return self._entries

    def keys(self) -> tuple[str, ...]:
        return tuple(e.key for e in self._entries)

    def groups(self) -> tuple[str, ...]:
        seen: set[str] = set()
        result: list[str] = []
        for e in self._entries:
            if e.group not in seen:
                seen.add(e.group)
                result.append(e.group)
        return tuple(result)

    def get(self, key: str) -> DependencySpec:
        if key not in self._key_index:
            known = ", ".join(self.keys()) + ", " + ", ".join(self.groups())
            raise UnknownDependency(f"unknown dependency or group '{key}'; known: {known}")
        return self._entries[self._key_index[key]]

    def _expand_name(self, name: str, acc: set[str], host: HostOs | None) -> None:
        if name in self._group_index:
            # expand group
            for e in self._entries:
                if e.group == name:
                    acc.add(e.key)
        elif name in self._key_index:
            acc.add(name)
        else:
            known = ", ".join(self.keys()) + ", " + ", ".join(self.groups())
            raise UnknownDependency(f"unknown dependency or group '{name}'; known: {known}")

    def resolve(
        self,
        host: HostOs | None,
        *,
        only: Iterable[str] = (),
        extra: Iterable[str] = (),
        exclude: Iterable[str] = (),
    ) -> tuple[DependencySpec, ...]:
        only_set: set[str] = set()
        for n in only:
            self._expand_name(n, only_set, host)
        if only_set:
            starting = only_set
        else:
            starting = {e.key for e in self._entries if e.default and e.recipe(host) is not None}
        # add extras
        for n in extra:
            self._expand_name(n, starting, host)

        # add requires transitively
        def add_requires(key: str) -> None:
            for req in self._entries[self._key_index[key]].requires:
                if req not in starting:
                    starting.add(req)
                    add_requires(req)

        for k in list(starting):
            add_requires(k)
        # apply excludes
        exclude_set: set[str] = set()
        for n in exclude:
            self._expand_name(n, exclude_set, host)
        final_keys = starting - exclude_set
        # preserve order
        return tuple(e for e in self._entries if e.key in final_keys)
