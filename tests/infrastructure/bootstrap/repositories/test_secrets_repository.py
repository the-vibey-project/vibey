# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""
Unit tests for SecretsRepository.

Tests Azure Key Vault integration for secure secrets management.
"""

import os
from unittest.mock import patch

import pytest

from tests.fakes.azure_repositories import InMemoryKeyVault
from vibey.infrastructure.bootstrap.repositories.secrets_repository import SecretsRepository

VAULT = "https://test.vault.azure.net"


@pytest.mark.unit
class TestSecretsRepository:
    """Test suite for SecretsRepository."""

    def test_init_without_vault_url_uses_env_only(self):
        """Test initialization without vault URL uses environment variables only."""
        with patch.dict(os.environ, {}, clear=True):
            repo = SecretsRepository()

            assert repo.vault_url is None
            assert repo._key_vault_available is False
            assert repo._secret_client is None

    def test_init_with_vault_url(self):
        """Test initialization with vault URL."""
        vault = InMemoryKeyVault()
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)

        assert repo.vault_url == VAULT
        assert vault.vault_url == VAULT
        assert repo.is_available() is True

    def test_get_secret_from_environment(self):
        """Test get_secret retrieves from environment when Key Vault unavailable."""
        repo = SecretsRepository()

        with patch.dict(os.environ, {"TEST_SECRET": "env-secret-value"}):
            result = repo.get_secret("TEST_SECRET")

            assert result == "env-secret-value"

    def test_get_secret_returns_none_when_not_found(self):
        """Test get_secret returns None when secret not found."""
        repo = SecretsRepository()

        with patch.dict(os.environ, {}, clear=True):
            result = repo.get_secret("MISSING_SECRET")

            assert result is None

    def test_get_secret_from_key_vault(self):
        """Test get_secret retrieves from Key Vault when available."""
        vault = InMemoryKeyVault({"database-password": "vault-secret-value"})
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)

        assert repo.get_secret("database-password") == "vault-secret-value"
        assert vault.reads == ["database-password"]

    def test_is_available_returns_true_when_key_vault_available(self):
        """Test is_available() returns True when Key Vault is available."""
        repo = SecretsRepository(vault_url=VAULT, client_factory=InMemoryKeyVault())

        assert repo.is_available() is True

    def test_is_available_returns_false_when_no_key_vault(self):
        """Test is_available() returns False when Key Vault not available."""
        repo = SecretsRepository()

        result = repo.is_available()

        assert result is False

    def test_clear_cache_clears_cache(self):
        """Test clear_cache() clears the secrets cache."""
        repo = SecretsRepository()
        repo._cache = {"secret1": "value1"}

        repo.clear_cache()

        assert repo._cache == {}

    def test_init_with_import_error_falls_back_to_env(self):
        """Test initialization falls back to environment when Azure SDK import fails."""
        vault = InMemoryKeyVault(construction_error=ImportError("Module not found"))
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)

        assert repo.vault_url == VAULT
        assert repo.is_available() is False
        assert repo.set_secret("a", "b") is False

    def test_init_with_auth_error_falls_back_to_env(self):
        """Test initialization falls back to environment when Azure auth fails."""
        vault = InMemoryKeyVault(construction_error=Exception("Auth failed"))
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)

        assert repo.vault_url == VAULT
        assert repo.is_available() is False
        assert repo.set_secret("a", "b") is False

    def test_get_secret_with_key_vault_error_falls_back_to_env(self):
        """Test get_secret falls back to environment when Key Vault call fails."""
        vault = InMemoryKeyVault()
        vault.failing = Exception("Key Vault error")
        with patch.dict(os.environ, {"TEST_SECRET": "fallback-value"}):
            repo = SecretsRepository(vault_url=VAULT, client_factory=vault)
            assert repo.get_secret("TEST_SECRET") == "fallback-value"

    def test_get_secret_uses_cache(self):
        """Test get_secret uses cached value when available."""
        vault = InMemoryKeyVault()
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)
        repo._cache["CACHED_SECRET"] = "cached-value"

        assert repo.get_secret("CACHED_SECRET") == "cached-value"
        assert vault.reads == []

    def test_get_secret_with_hyphen_tries_underscore_in_env(self):
        """Test get_secret tries underscore variant when looking in environment."""
        repo = SecretsRepository()

        # Secret name has hyphen, but env var uses underscore
        with patch.dict(os.environ, {"DATABASE_PASSWORD": "env-value"}):
            result = repo.get_secret("DATABASE-PASSWORD")

            assert result == "env-value"

    def test_get_secret_caches_value_from_key_vault(self):
        """Test get_secret caches values retrieved from Key Vault."""
        vault = InMemoryKeyVault({"MY_SECRET": "vault-value"})
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)

        assert repo.get_secret("MY_SECRET") == "vault-value"
        assert repo.get_secret("MY_SECRET") == "vault-value"
        assert vault.reads == ["MY_SECRET"]

    def test_get_secret_caches_value_from_environment(self):
        """Test get_secret caches values retrieved from environment."""
        repo = SecretsRepository()

        with patch.dict(os.environ, {"ENV_SECRET": "env-value"}):
            # First call
            result1 = repo.get_secret("ENV_SECRET")
            assert result1 == "env-value"
            assert "ENV_SECRET" in repo._cache

            # Second call should use cache
            result2 = repo.get_secret("ENV_SECRET")
            assert result2 == "env-value"

    def test_set_secret_without_key_vault_returns_false(self):
        """Test set_secret returns False when Key Vault not available."""
        repo = SecretsRepository()  # No vault URL

        result = repo.set_secret("MY_SECRET", "secret-value")

        assert result is False

    def test_set_secret_with_key_vault(self):
        """Test set_secret stores secret in Key Vault."""
        vault = InMemoryKeyVault()
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)

        assert repo.set_secret("MY-SECRET", "secret-value") is True
        assert vault.versions == {"MY-SECRET": ["secret-value"]}

    def test_set_secret_with_error(self):
        """Test set_secret handles errors gracefully."""
        vault = InMemoryKeyVault()
        vault.failing = Exception("Set secret failed")
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)

        assert repo.set_secret("MY-SECRET", "secret-value") is False
        assert vault.versions == {}

    def test_delete_secret_without_key_vault_returns_false(self):
        """Test delete_secret returns False when Key Vault not available."""
        repo = SecretsRepository()  # No vault URL

        result = repo.delete_secret("MY_SECRET")

        assert result is False

    def test_delete_secret_with_key_vault(self):
        """Test delete_secret removes secret from Key Vault."""
        vault = InMemoryKeyVault({"MY-SECRET": "v"})
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)
        repo._cache["MY-SECRET"] = "cached-value"

        assert repo.delete_secret("MY-SECRET") is True
        assert vault.versions == {}
        assert "MY-SECRET" not in repo._cache

    def test_delete_secret_with_error(self):
        """Test delete_secret handles errors gracefully."""
        vault = InMemoryKeyVault()
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)

        assert repo.delete_secret("MY-SECRET") is False

    def test_list_secrets_without_key_vault(self):
        """Test list_secrets returns empty dict when Key Vault not available."""
        repo = SecretsRepository()

        result = repo.list_secrets()

        assert result == {}

    def test_list_secrets_with_key_vault(self):
        """Test list_secrets retrieves secret metadata from Key Vault."""
        vault = InMemoryKeyVault({"secret1": "a", "secret2": "b"})
        vault.disabled.add("secret2")
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)

        assert repo.list_secrets() == {
            "secret1": "Key Vault (enabled: True)",
            "secret2": "Key Vault (enabled: False)",
        }

    def test_list_secrets_with_error(self):
        """Test list_secrets handles errors gracefully."""
        vault = InMemoryKeyVault({"secret1": "a"})
        vault.failing = Exception("List failed")
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)

        assert repo.list_secrets() == {}

    def test_list_secrets_skips_properties_without_a_name(self):
        """A property the vault returns without a name cannot be listed, and is left out."""
        vault = InMemoryKeyVault({"kept": "a"})
        vault.nameless = 1
        repo = SecretsRepository(vault_url=VAULT, client_factory=vault)

        assert repo.list_secrets() == {"kept": "Key Vault (enabled: True)"}
