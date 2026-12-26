# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory Key Vault and App Configuration, standing behind the client factories."""

from __future__ import annotations

import logging
from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from vibey.infrastructure.bootstrap.repositories.interfaces.azure_config_provider_factory_interface import (
    AzureConfigProviderFactoryInterface,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.azure_secret_client_factory_interface import (
    AzureSecretClientFactoryInterface,
)


class ResourceNotFoundError(Exception):
    """What a missing secret raises; named as the Azure SDK names it."""


@dataclass(frozen=True)
class SecretBundle:
    value: str
    version: int


@dataclass(frozen=True)
class SecretProperties:
    name: str | None
    enabled: bool = True


class _Deletion:
    def wait(self) -> None:
        return None


class InMemoryKeyVault(AzureSecretClientFactoryInterface):
    """Both the factory and the client. Every `set_secret` adds a version.
    `construction_error` scripts a failing factory call; `failing` scripts every operation."""

    def __init__(
        self,
        secrets: Mapping[str, str] | None = None,
        *,
        construction_error: Exception | None = None,
    ) -> None:
        self.versions: dict[str, list[str]] = {k: [v] for k, v in (secrets or {}).items()}
        self.disabled: set[str] = set()
        self.nameless = 0
        self.vault_url: str | None = None
        self.reads: list[str] = []
        self.failing: Exception | None = None
        self._construction_error = construction_error

    def create(self, vault_url: str) -> InMemoryKeyVault:
        if self._construction_error is not None:
            raise self._construction_error
        self.vault_url = vault_url
        return self

    def _check(self) -> None:
        if self.failing is not None:
            raise self.failing

    def get_secret(self, name: str) -> SecretBundle:
        self.reads.append(name)
        self._check()
        if name not in self.versions:
            raise ResourceNotFoundError(name)
        return SecretBundle(self.versions[name][-1], len(self.versions[name]))

    def set_secret(self, name: str, value: str) -> None:
        self._check()
        self.versions.setdefault(name, []).append(value)

    def begin_delete_secret(self, name: str) -> _Deletion:
        self._check()
        if self.versions.pop(name, None) is None:
            raise ResourceNotFoundError(name)
        return _Deletion()

    def list_properties_of_secrets(self) -> list[SecretProperties]:
        self._check()
        listed = [SecretProperties(name, name not in self.disabled) for name in self.versions]
        return [SecretProperties(None)] * self.nameless + listed


class InMemoryAppConfiguration(AzureConfigProviderFactoryInterface):
    """Both the factory and the provider. `set` changes the store; the provider sees it
    only after `refresh`, as the SDK's provider does."""

    def __init__(self, values: Mapping[str, str] | None = None) -> None:
        self._store: dict[str, str] = dict(values or {})
        self._loaded: dict[str, str] = {}
        self.connection_string: str | None = None
        self.failing: Exception | None = None
        self.construction_error: Exception | None = None

    def create(self, connection_string: str, logger: logging.Logger) -> InMemoryAppConfiguration:
        if self.construction_error is not None:
            raise self.construction_error
        self.connection_string = connection_string
        self._loaded = dict(self._store)
        return self

    def set(self, key: str, value: str) -> None:
        self._store[key] = value

    def refresh(self) -> None:
        self._loaded = dict(self._store)

    def get(self, key: str) -> str | None:
        if self.failing is not None:
            raise self.failing
        return self._loaded.get(key)

    def __iter__(self) -> Iterator[str]:
        if self.failing is not None:
            raise self.failing
        return iter(self._loaded)
