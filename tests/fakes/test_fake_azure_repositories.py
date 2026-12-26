# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Key Vault and App Configuration fakes behave as the repositories expect."""

from __future__ import annotations

import logging

import pytest

from tests.fakes.azure_repositories import (
    InMemoryAppConfiguration,
    InMemoryKeyVault,
    ResourceNotFoundError,
)
from vibey.infrastructure.bootstrap.repositories.azure_config_provider_factory import (
    AzureConfigProviderFactory,
)
from vibey.infrastructure.bootstrap.repositories.azure_secret_client_factory import (
    AzureSecretClientFactory,
)


def test_key_vault_versions_secrets_and_404s_the_missing() -> None:
    vault = InMemoryKeyVault({"a": "1"})

    vault.set_secret("a", "2")

    assert (vault.get_secret("a").value, vault.get_secret("a").version) == ("2", 2)
    with pytest.raises(ResourceNotFoundError):
        vault.get_secret("missing")
    with pytest.raises(ResourceNotFoundError):
        vault.begin_delete_secret("missing")


def test_key_vault_can_fail_authentication_on_cue() -> None:
    vault = InMemoryKeyVault(construction_error=PermissionError("auth"))

    with pytest.raises(PermissionError):
        vault.create("https://x.vault.azure.net")


def test_app_configuration_refresh_picks_up_changes() -> None:
    store = InMemoryAppConfiguration({"k": "1"})
    provider = store.create("Endpoint=x", logging.getLogger(__name__))

    store.set("k", "2")

    assert provider.get("k") == "1"
    provider.refresh()
    assert provider.get("k") == "2"
    assert list(provider) == ["k"]


def test_the_production_secret_factory_builds_a_client_for_the_vault() -> None:
    client = AzureSecretClientFactory().create("https://x.vault.azure.net")

    assert client.vault_url == "https://x.vault.azure.net"


def test_the_production_config_factory_loads_with_a_credential_chain() -> None:
    seen: dict[str, object] = {}

    def load(**kwargs: object) -> str:
        seen.update(kwargs)
        return "provider"

    factory = AzureConfigProviderFactory(load=load)

    assert factory.create("Endpoint=x", logging.getLogger(__name__)) == "provider"
    assert seen["connection_string"] == "Endpoint=x"
    assert type(seen["keyvault_credential"]).__name__ == "ChainedTokenCredential"
