# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""
Unit Tests for ApplicationBootstrap.

The configuration repository factory and the telemetry manager are injected.
"""

from collections.abc import Iterator

import pytest

from tests.fakes.application_bootstrap import (
    InMemoryTelemetryManager,
    ScriptedConfigRepositoryFactory,
)
from vibey.infrastructure.bootstrap.repositories.enhanced_config_repository import (
    EnhancedConfigRepository,
)
from vibey.infrastructure.bootstrap.repositories.enhanced_config_repository_factory import (
    EnhancedConfigRepositoryFactory,
)
from vibey.infrastructure.bootstrap.services.application_bootstrap import ApplicationBootstrap
from vibey.infrastructure.bootstrap.services.telemetry_manager import TelemetryManager


class _UnmeasurableRepository(EnhancedConfigRepository):
    def get_repository_metrics(self) -> dict[str, object]:
        raise RuntimeError("Metrics error")


def _bootstrap(
    factory: ScriptedConfigRepositoryFactory | None = None,
    telemetry: InMemoryTelemetryManager | None = None,
    secrets_repository: object = None,
) -> ApplicationBootstrap:
    return ApplicationBootstrap(
        secrets_repository=secrets_repository,
        config_repository_factory=factory or ScriptedConfigRepositoryFactory(),
        telemetry=telemetry or InMemoryTelemetryManager(),
    )


@pytest.fixture
def last_initialized_repo() -> Iterator[None]:
    """`initialize_application` publishes its repository process-wide; put it back."""
    previous = ApplicationBootstrap._last_initialized_repo
    yield
    ApplicationBootstrap._last_initialized_repo = previous


class TestApplicationBootstrap:
    """Test ApplicationBootstrap initialization and phased startup."""

    def test_defaults_are_production_collaborators(self) -> None:
        bootstrap = ApplicationBootstrap()

        assert isinstance(bootstrap.config_repository_factory, EnhancedConfigRepositoryFactory)
        assert bootstrap.telemetry is TelemetryManager.telemetry_manager_instance()
        assert bootstrap.secrets_repository is None
        assert bootstrap.config_repository is None
        assert bootstrap.is_bootstrap_completed() is False

    def test_production_factory_builds_an_enhanced_repository(self) -> None:
        repository = EnhancedConfigRepositoryFactory().create(None, None, False)

        assert isinstance(repository, EnhancedConfigRepository)

    def test_initialize_complete_flow(self) -> None:
        factory = ScriptedConfigRepositoryFactory()
        telemetry = InMemoryTelemetryManager()
        bootstrap = _bootstrap(factory, telemetry)

        repository = bootstrap.initialize()

        assert repository is factory.repository
        assert bootstrap.config_repository is repository
        assert bootstrap.is_bootstrap_completed() is True
        assert telemetry.configurations == [None]
        assert telemetry.upgrades == [repository]
        assert len(factory.requests) == 1
        assert factory.requests[0].auto_load_to_environ is True

    def test_initialize_passes_the_app_configuration_connection_string(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("AZURE_APP_CONFIGURATION_CONNECTION_STRING", "Endpoint=x")
        factory = ScriptedConfigRepositoryFactory(repository=EnhancedConfigRepository())

        _bootstrap(factory).initialize()

        assert factory.requests[0].app_config_connection_string == "Endpoint=x"

    def test_initialize_with_a_tracer_from_the_environment(self) -> None:
        bootstrap = _bootstrap(telemetry=InMemoryTelemetryManager(tracer=object()))

        bootstrap.initialize()

        assert bootstrap.is_bootstrap_completed() is True

    def test_initialize_with_config_loading_error(self) -> None:
        factory = ScriptedConfigRepositoryFactory(failing=Exception("Config loading failed"))
        bootstrap = _bootstrap(factory)

        with pytest.raises(RuntimeError, match="Application bootstrap failed"):
            bootstrap.initialize()

        assert bootstrap.is_bootstrap_completed() is False
        assert bootstrap.config_repository is None

    def test_initialize_idempotent(self) -> None:
        factory = ScriptedConfigRepositoryFactory()
        bootstrap = _bootstrap(factory)

        assert bootstrap.initialize() is bootstrap.initialize()
        assert len(factory.requests) == 1


class TestApplicationBootstrapLogging:
    """Test ApplicationBootstrap logging functionality."""

    def test_get_config_repository_before_and_after_init(self) -> None:
        bootstrap = _bootstrap()
        assert bootstrap.get_config_repository() is None

        repository = bootstrap.initialize()

        assert bootstrap.get_config_repository() is repository

    def test_telemetry_upgrade_successful(self) -> None:
        telemetry = InMemoryTelemetryManager(upgrade=True, upgrade_tracer=object())

        _bootstrap(telemetry=telemetry).initialize()

        assert telemetry.tracer is not None
        assert len(telemetry.upgrades) == 1

    def test_telemetry_upgrade_failed(self) -> None:
        """An upgrade was attempted but left no tracer; the bootstrap still completes."""
        bootstrap = _bootstrap(telemetry=InMemoryTelemetryManager(upgrade=True))

        bootstrap.initialize()

        assert bootstrap.is_bootstrap_completed() is True

    def test_finalize_configuration_with_metrics_error(self) -> None:
        factory = ScriptedConfigRepositoryFactory(repository=_UnmeasurableRepository())
        bootstrap = _bootstrap(factory)

        bootstrap.initialize()

        assert bootstrap.is_bootstrap_completed() is True

    def test_bootstrap_with_secrets_repository(self) -> None:
        secrets_repository = object()
        factory = ScriptedConfigRepositoryFactory(repository=EnhancedConfigRepository())
        bootstrap = _bootstrap(factory, secrets_repository=secrets_repository)

        bootstrap.initialize()

        assert bootstrap.secrets_repository is secrets_repository
        assert factory.requests[0].secrets_repository is secrets_repository


@pytest.mark.usefixtures("last_initialized_repo")
class TestInitializeApplication:
    """Test the initialize_application convenience function."""

    @pytest.mark.parametrize("secrets_repository", [None, object()])
    def test_initialize_application(self, secrets_repository: object) -> None:
        factory = ScriptedConfigRepositoryFactory()

        result = ApplicationBootstrap.initialize_application(
            secrets_repository=secrets_repository,
            config_repository_factory=factory,
            telemetry=InMemoryTelemetryManager(),
        )

        assert result is factory.repository
        assert factory.requests[0].secrets_repository is secrets_repository
        assert ApplicationBootstrap.get_last_initialized_repo() is result


def test_finalizing_without_a_config_repository_skips_metrics_and_does_not_fail() -> None:
    """No repository was built (e.g. nothing to load): there are no metrics to read."""
    bootstrap = _bootstrap()
    assert bootstrap.config_repository is None
    assert bootstrap._finalize_configuration_loading() is None
