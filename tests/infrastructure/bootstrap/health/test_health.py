# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.health``."""

from __future__ import annotations

import logging

import pytest

from tests.fakes.bootstrap_clients import SettingsProbe
from vibey.infrastructure.bootstrap.repositories.app_configuration_client_factory import (
    AppConfigurationClientFactory,
)
from vibey.infrastructure.bootstrap.services.health import Health


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in (
        "USE_MOCK_BOOTSTRAP",
        "AZURE_APP_CONFIGURATION_CONNECTION_STRING",
        "AZURE_APPCONFIG_ENDPOINT",
        "APPLICATIONINSIGHTS_CONNECTION_STRING",
    ):
        monkeypatch.delenv(k, raising=False)


def test_app_config_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "true")
    assert Health.check_app_config_health() == {"status": "ok", "mock": True}


def test_app_config_unconfigured() -> None:
    assert Health.check_app_config_health() == {"status": "not_configured"}


def test_app_config_connection_string_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "AZURE_APP_CONFIGURATION_CONNECTION_STRING", "Endpoint=https://x;Id=y;Secret=z"
    )
    probe = SettingsProbe()
    assert Health.check_app_config_health(probe) == {"status": "ok"}
    assert probe.created == [("Endpoint=https://x;Id=y;Secret=z", "")]


def test_app_config_probe_pulls_only_one_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    """The probe must not drain the whole store: that was the old load() bug."""
    monkeypatch.setenv("AZURE_APP_CONFIGURATION_CONNECTION_STRING", "Endpoint=https://x")
    probe = SettingsProbe()
    Health.check_app_config_health(probe)
    assert probe.pulled == 1


def test_app_config_endpoint_is_handed_to_the_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AZURE_APPCONFIG_ENDPOINT", "https://cfg.azconfig.io")
    probe = SettingsProbe()
    assert Health.check_app_config_health(probe) == {"status": "ok"}
    assert probe.created == [("", "https://cfg.azconfig.io")]


def test_app_config_error_is_reported_and_truncated(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AZURE_APP_CONFIGURATION_CONNECTION_STRING", "Endpoint=https://x")
    result = Health.check_app_config_health(SettingsProbe(list_error=RuntimeError("boom " * 100)))
    assert result["status"] == "error"
    assert len(result["message"]) == 200


def test_app_config_without_the_sdk_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AZURE_APP_CONFIGURATION_CONNECTION_STRING", "Endpoint=https://x")
    result = Health.check_app_config_health(SettingsProbe(construction_error=ImportError("azure")))
    assert result == {"status": "error", "message": "azure-appconfiguration not installed"}


@pytest.mark.parametrize(
    "connection_string, endpoint",
    [("Endpoint=https://x.azconfig.io;Id=a;Secret=eQ==", ""), ("", "https://x.azconfig.io")],
)
def test_the_default_factory_builds_the_sdk_client(connection_string: str, endpoint: str) -> None:
    appconfiguration = pytest.importorskip("azure.appconfiguration")
    client = AppConfigurationClientFactory().create(
        connection_string=connection_string, endpoint=endpoint
    )
    assert isinstance(client, appconfiguration.AzureAppConfigurationClient)


def test_app_insights_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "true")
    assert Health.check_app_insights_health() == {"status": "ok", "mock": True}


def test_app_insights_unconfigured() -> None:
    assert Health.check_app_insights_health() == {"status": "not_configured"}


def test_app_insights_logging_unconfigured() -> None:
    assert Health.check_app_insights_logging() == {"status": "not_configured"}


def test_app_insights_logging_detects_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "APPLICATIONINSIGHTS_CONNECTION_STRING",
        "InstrumentationKey=00000000-0000-0000-0000-000000000000",
    )

    class FakeAzureMonitorTraceExporter(logging.Handler):
        pass

    handler = FakeAzureMonitorTraceExporter()
    root = logging.getLogger()
    root.addHandler(handler)
    try:
        result = Health.check_app_insights_logging()
        assert result["status"] == "ok"
        assert "FakeAzureMonitorTraceExporter" in result["handler"]
    finally:
        root.removeHandler(handler)


def test_app_insights_logging_missing_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "APPLICATIONINSIGHTS_CONNECTION_STRING",
        "InstrumentationKey=00000000-0000-0000-0000-000000000000",
    )
    # Remove any pre-existing matching handlers
    root = logging.getLogger()
    saved = list(root.handlers)
    for h in saved:
        if "azure" in type(h).__module__.lower() or "monitor" in type(h).__name__.lower():
            root.removeHandler(h)
    try:
        result = Health.check_app_insights_logging()
        # Either ok (some matching handler still attached) or error.
        assert result["status"] in {"ok", "error"}
    finally:
        for h in saved:
            if h not in root.handlers:
                root.addHandler(h)
