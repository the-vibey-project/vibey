# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""
Unit tests for EnhancedConfigRepository.

App Configuration and Key Vault are the in-memory fakes, handed in through the factory seams.
"""

import logging
import os

import pytest

from tests.fakes.azure_repositories import InMemoryAppConfiguration, InMemoryKeyVault
from vibey.infrastructure.bootstrap.repositories.enhanced_config_repository import (
    EnhancedConfigRepository,
)
from vibey.infrastructure.bootstrap.repositories.secrets_repository import SecretsRepository

CONNECTION = "Endpoint=https://test.azconfig.io;Id=test-id;Secret=test-secret"


class _BrokenSecrets(SecretsRepository):
    """A secrets repository whose listing raises, which the real one never does."""

    def list_secrets(self) -> dict[str, str]:
        raise RuntimeError("Secrets error")


def _secrets(values: dict[str, str] | None = None) -> tuple[SecretsRepository, InMemoryKeyVault]:
    vault = InMemoryKeyVault(values)
    return SecretsRepository("https://test.vault.azure.net", client_factory=vault), vault


def _repo(store: InMemoryAppConfiguration, **kwargs: object) -> EnhancedConfigRepository:
    return EnhancedConfigRepository(CONNECTION, provider_factory=store, **kwargs)  # type: ignore[arg-type]


@pytest.fixture(autouse=True)
def _empty_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ):
        monkeypatch.delenv(key)


class TestEnhancedConfigRepository:
    def test_init_with_connection_string(self):
        store = InMemoryAppConfiguration()

        repo = _repo(store)

        assert repo.app_config_connection_string == CONNECTION
        assert store.connection_string == CONNECTION
        assert repo.is_app_config_available() is True
        assert repo.is_available() is True

    def test_init_without_a_connection_string_uses_environment_only(self):
        repo = EnhancedConfigRepository()

        assert repo.app_config_connection_string is None
        assert repo.is_app_config_available() is False
        assert repo.is_key_vault_available() is False

    def test_get_value_from_app_config(self):
        repo = _repo(InMemoryAppConfiguration({"DATABASE_HOST": "db"}))

        assert repo.get_value("DATABASE_HOST") == "db"

    def test_get_value_from_environment(self):
        os.environ["TEST_ENV_VAR"] = "env-value"

        assert EnhancedConfigRepository().get_value("TEST_ENV_VAR") == "env-value"

    def test_get_value_returns_default_when_not_found(self):
        repo = EnhancedConfigRepository()

        assert repo.get_value("MISSING_KEY", default="default-value") == "default-value"

    def test_get_value_returns_cache(self):
        repo = _repo(InMemoryAppConfiguration({"CACHED_KEY": "remote"}))
        repo._cache["CACHED_KEY"] = "cached_value"

        assert repo.get_value("CACHED_KEY") == "cached_value"

    def test_get_value_with_app_config_error(self):
        store = InMemoryAppConfiguration()
        repo = _repo(store)
        store.failing = Exception("App Config error")

        assert repo.get_value("TEST_KEY", default="default_value") == "default_value"

    def test_get_value_falls_back_to_the_secrets_repository(self):
        secrets, vault = _secrets({"SECRET_KEY": "secret_value"})
        repo = _repo(InMemoryAppConfiguration(), secrets_repository=secrets)

        assert repo.get_value("SECRET_KEY") == "secret_value"
        assert vault.reads == ["SECRET_KEY"]

    def test_a_secrets_repository_that_has_no_value_yields_the_default(self):
        secrets, _ = _secrets()
        repo = EnhancedConfigRepository(secrets_repository=secrets)

        assert repo.get_value("NO_SUCH_KEY", default="fallback") == "fallback"
        assert "NO_SUCH_KEY" not in repo._cache

    def test_get_secret_value_from_secrets_repo(self):
        secrets, _ = _secrets({"DATABASE_PASSWORD": "resolved"})
        repo = _repo(InMemoryAppConfiguration(), secrets_repository=secrets)

        assert repo.get_secret_value("DATABASE_PASSWORD") == "resolved"

    def test_get_secret_value_returns_default_when_no_secrets_repo(self):
        repo = _repo(InMemoryAppConfiguration({"API_KEY": "from-app-config"}))

        assert repo.get_secret_value("API_KEY", default="default-secret") == "default-secret"

    def test_get_secret_value_not_found(self):
        secrets, _ = _secrets()
        repo = EnhancedConfigRepository(secrets_repository=secrets)

        assert repo.get_secret_value("MISSING", default="default_value") == "default_value"

    def test_get_all_values_from_app_config(self):
        repo = _repo(InMemoryAppConfiguration({"KEY1": "value1", "KEY2": "value2"}))

        assert {"KEY1": "value1", "KEY2": "value2"}.items() <= repo.get_all_values().items()

    def test_get_all_values_with_provider_error(self):
        store = InMemoryAppConfiguration({"KEY1": "value1"})
        repo = _repo(store)
        store.failing = Exception("Iteration error")
        os.environ["LOCAL"] = "yes"

        values = repo.get_all_values()
        assert values["LOCAL"] == "yes"
        assert "KEY1" not in values

    def test_get_all_values_includes_cache_when_no_provider(self):
        repo = EnhancedConfigRepository()
        repo._cache = {"CACHED_KEY": "cached-value"}

        assert repo.get_all_values()["CACHED_KEY"] == "cached-value"

    def test_get_all_values_skips_provider_keys_whose_value_is_none(self):
        store = InMemoryAppConfiguration({"PRESENT": "yes", "ABSENT": None})  # type: ignore[dict-item]

        values = _repo(store).get_all_values()
        assert values["PRESENT"] == "yes"
        assert "ABSENT" not in values

    def test_load_to_environ_loads_configs_to_os_environ(self):
        repo = _repo(InMemoryAppConfiguration({"CONFIG_KEY": "config-value"}))

        assert repo.load_to_environ() == 1
        assert os.environ["CONFIG_KEY"] == "config-value"

    def test_load_to_environ_preserves_existing_values(self):
        os.environ.update({"USE_MOCK_SHAREPOINT": "true", "AZURE_TENANT_ID": "local-tenant-id"})
        repo = _repo(
            InMemoryAppConfiguration(
                {
                    "USE_MOCK_SHAREPOINT": "false",
                    "AZURE_TENANT_ID": "remote-tenant-id",
                    "NEW_CONFIG_KEY": "new-value",
                }
            )
        )

        assert repo.load_to_environ() == 1
        assert os.environ["USE_MOCK_SHAREPOINT"] == "true"
        assert os.environ["AZURE_TENANT_ID"] == "local-tenant-id"
        assert os.environ["NEW_CONFIG_KEY"] == "new-value"

    def test_load_to_environ_logs_skipped_keys(self, caplog):
        os.environ["EXISTING_KEY"] = "local-value"
        repo = _repo(InMemoryAppConfiguration({"EXISTING_KEY": "remote-value"}))

        with caplog.at_level(logging.DEBUG, logger=EnhancedConfigRepository.logger.name):
            repo.load_to_environ()

        [record] = [
            r for r in caplog.records if getattr(r, "operation", "") == "load_to_environ_skip"
        ]
        assert (record.key, record.local_value, record.remote_value) == (
            "EXISTING_KEY",
            "local-value",
            "remote-value",
        )

    def test_load_to_environ_with_none_value(self):
        repo = _repo(InMemoryAppConfiguration({"KEY1": "value1", "KEY2": None}))  # type: ignore[dict-item]

        assert repo.load_to_environ() == 1
        assert os.environ["KEY1"] == "value1"
        assert "KEY2" not in os.environ

    def test_load_to_environ_with_error(self):
        store = InMemoryAppConfiguration({"KEY1": "value1"})
        repo = _repo(store)
        store.failing = Exception("Load error")

        assert repo.load_to_environ() == 0

    def test_load_to_environ_with_no_provider_does_nothing(self):
        assert EnhancedConfigRepository().load_to_environ() == 0

    def test_load_to_environ_with_secrets_repository(self):
        secrets, _ = _secrets({"SECRET1": "a", "SECRET2": "b"})
        repo = EnhancedConfigRepository(secrets_repository=secrets)

        assert repo.load_to_environ() == 2
        assert os.environ["SECRET1"] == "Key Vault (enabled: True)"
        assert os.environ["SECRET2"] == "Key Vault (enabled: True)"

    def test_load_to_environ_skips_a_secret_already_set(self):
        os.environ["SECRET1"] = "local"
        secrets, _ = _secrets({"SECRET1": "a"})

        assert EnhancedConfigRepository(secrets_repository=secrets).load_to_environ() == 0
        assert os.environ["SECRET1"] == "local"

    def test_load_to_environ_with_secrets_error(self):
        secrets = _BrokenSecrets()

        assert EnhancedConfigRepository(secrets_repository=secrets).load_to_environ() == 0

    def test_refresh_picks_up_a_change(self):
        store = InMemoryAppConfiguration({"KEY": "old"})
        repo = _repo(store)
        assert repo.get_value("KEY") == "old"

        store.set("KEY", "new")
        repo.refresh()

        assert repo.get_value("KEY") == "new"

    def test_refresh_without_provider_does_nothing(self):
        repo = EnhancedConfigRepository()

        repo.refresh()

        assert repo.is_app_config_available() is False

    def test_get_repository_metrics_returns_correct_metrics(self):
        secrets, _ = _secrets({"secret1": "a", "secret2": "b"})
        repo = _repo(
            InMemoryAppConfiguration({"KEY1": "1", "KEY2": "2"}), secrets_repository=secrets
        )
        repo._cache = {"key1": "value1", "key2": "value2"}

        metrics = repo.get_repository_metrics()

        assert metrics["app_config_available"] is True
        assert metrics["secrets_repository_available"] is True
        assert metrics["cached_keys_count"] == 2
        assert metrics["app_config_count"] == 2
        assert metrics["secrets_count"] == 2

    def test_clear_cache_clears_cache(self):
        repo = _repo(InMemoryAppConfiguration())
        repo._cache = {"key": "value"}

        repo.clear_cache()

        assert repo._cache == {}

    def test_is_key_vault_available_returns_true(self):
        secrets, _ = _secrets()
        repo = _repo(InMemoryAppConfiguration(), secrets_repository=secrets)

        assert repo.is_key_vault_available() is True

    def test_init_with_import_error_falls_back_to_env(self):
        store = InMemoryAppConfiguration()
        store.construction_error = ImportError("Module not found")

        repo = _repo(store)

        assert repo.is_app_config_available() is False
        assert repo.get_value("X", default="d") == "d"

    def test_init_with_connection_error_falls_back_to_env(self):
        store = InMemoryAppConfiguration()
        store.construction_error = Exception("Connection failed")

        assert _repo(store).is_app_config_available() is False


class TestCreateEnhancedConfigRepository:
    def test_create_with_connection_string_env_var(self):
        os.environ["AZURE_APP_CONFIGURATION_CONNECTION_STRING"] = CONNECTION
        store = InMemoryAppConfiguration()

        repo = EnhancedConfigRepository.create_enhanced_config_repository(provider_factory=store)

        assert isinstance(repo, EnhancedConfigRepository)
        assert store.connection_string == CONNECTION

    def test_create_without_env_vars_returns_env_only_repo(self):
        repo = EnhancedConfigRepository.create_enhanced_config_repository()

        assert repo.is_app_config_available() is False

    def test_create_with_auto_load_to_environ(self):
        EnhancedConfigRepository.create_enhanced_config_repository(
            CONNECTION,
            auto_load_to_environ=True,
            provider_factory=InMemoryAppConfiguration({"TEST_CONFIG": "test-value"}),
        )

        assert os.environ["TEST_CONFIG"] == "test-value"

    def test_create_with_secrets_repository(self):
        secrets, _ = _secrets()

        repo = EnhancedConfigRepository.create_enhanced_config_repository(
            CONNECTION,
            secrets_repository=secrets,
            provider_factory=InMemoryAppConfiguration(),
        )

        assert repo.secrets_repository is secrets
