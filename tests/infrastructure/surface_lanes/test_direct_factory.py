# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Each surface's direct adapter, chosen from the configuration (draft ADR-0047 §2)."""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import replace

import pytest

from tests.fakes.http import InMemoryHttpServer
from tests.fakes.smtp import InMemorySmtpServer
from tests.fakes.sockets import InMemoryRedis
from vibey.domain.engine.models.blob_config import BlobConfig
from vibey.domain.engine.models.cache_config import CacheConfig
from vibey.domain.engine.models.config_store_config import ConfigStoreConfig
from vibey.domain.engine.models.docs_config import DocsConfig
from vibey.domain.engine.models.email_config import EmailConfig
from vibey.domain.engine.models.files_config import FilesConfig
from vibey.domain.engine.models.messaging_config import MessagingConfig
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.secrets_config import SecretsConfig
from vibey.domain.engine.models.siem_config import SiemConfig
from vibey.domain.engine.models.sms_config import SmsConfig
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.models.tracker_config import TrackerConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.engine.services.direct_surface_factory import DirectSurfaceFactory
from vibey.infrastructure.engine.services.interfaces.direct_surface_factory_interface import (
    DirectSurfaceFactoryInterface,
)

REAL = {
    SurfaceName.TRACKER: "PlaneTrackerAdapter",
    SurfaceName.DOCS: "BookStackDocsAdapter",
    SurfaceName.SECRETS: "OpenBaoSecretsAdapter",
    SurfaceName.FILES: "NextcloudFilesAdapter",
    SurfaceName.EMAIL: "ForwardEmailAdapter",
    SurfaceName.SMS: "KannelSmsAdapter",
    SurfaceName.MESSAGING: "MatrixMessagingAdapter",
    SurfaceName.CONFIGURATION: "InfisicalConfigStoreAdapter",
    SurfaceName.CACHE: "RedisCacheAdapter",
    SurfaceName.BLOB: "GarageBlobAdapter",
    SurfaceName.SIEM: "WazuhSiemAdapter",
}

REQUIRED = {
    SurfaceName.TRACKER: ("url", "token", "workspace_slug", "project_id"),
    SurfaceName.DOCS: ("url", "token_id", "token_secret"),
    SurfaceName.SECRETS: ("url", "token"),
    SurfaceName.FILES: ("url", "user", "password"),
    SurfaceName.EMAIL: ("smtp_host", "smtp_port"),
    SurfaceName.SMS: ("url", "username", "password"),
    SurfaceName.MESSAGING: ("url", "token"),
    SurfaceName.CONFIGURATION: ("url", "token", "project_id"),
    SurfaceName.CACHE: ("url",),
    SurfaceName.BLOB: ("url", "access_key", "secret_key"),
    SurfaceName.SIEM: ("url",),
}


def _config(**extra: object) -> VibeyConfig:
    return VibeyConfig(
        project=ProjectConfig(name="demo"),
        tracker=TrackerConfig(url="http://plane", token="t", workspace_slug="w", project_id="p"),
        docs=DocsConfig(url="http://bs", token_id="i", token_secret="s", book_id=3),
        secrets=SecretsConfig(url="http://openbao", token="t"),
        files=FilesConfig(url="http://nc", user="u", password="p"),
        email=EmailConfig(smtp_host="smtp", smtp_port=587),
        sms=SmsConfig(url="http://sms", username="u", password="p"),
        messaging=MessagingConfig(url="http://mx", token="t"),
        config_store=ConfigStoreConfig(url="http://inf", token="t", project_id="p"),
        cache=CacheConfig(url="redis://cache:6379"),
        blob=BlobConfig(url="http://blob:3900", access_key="ak", secret_key="sk"),
        siem=SiemConfig(url="http://siem:9200"),
        **extra,  # type: ignore[arg-type]
    )


@pytest.mark.parametrize("surface", SurfaceName)
def test_no_config_is_all_in_memory(surface: SurfaceName) -> None:
    factory = DirectSurfaceFactory(None)

    assert factory.backend_name(surface).startswith("InMemory")
    assert factory.is_real(surface) is False


@pytest.mark.parametrize("surface", SurfaceName)
def test_a_full_config_builds_every_sovereign_adapter(surface: SurfaceName) -> None:
    factory = DirectSurfaceFactory(_config())

    assert factory.backend_name(surface) == REAL[surface]
    assert factory.is_real(surface) is True


@pytest.mark.parametrize(
    ("surface", "key"), [(surface, key) for surface, keys in REQUIRED.items() for key in keys]
)
def test_a_missing_required_key_falls_back_to_memory(surface: SurfaceName, key: str) -> None:
    config = _config()
    table = surface.config_table
    missing = replace(getattr(config, table), **{key: None})

    factory = DirectSurfaceFactory(replace(config, **{table: missing}))

    assert factory.is_real(surface) is False


CALLS: dict[SurfaceName, Callable[[object], Awaitable[object]]] = {
    SurfaceName.TRACKER: lambda port: port.get_ticket_status("T"),  # type: ignore[attr-defined]
    SurfaceName.DOCS: lambda port: port.update_page("1", "c"),  # type: ignore[attr-defined]
    SurfaceName.SECRETS: lambda port: port.get_secret("k"),  # type: ignore[attr-defined]
    SurfaceName.FILES: lambda port: port.download_file("a"),  # type: ignore[attr-defined]
    SurfaceName.EMAIL: lambda port: port.send_email("a@b.c", "s", "b"),  # type: ignore[attr-defined]
    SurfaceName.SMS: lambda port: port.send_sms("+1", "m"),  # type: ignore[attr-defined]
    SurfaceName.MESSAGING: lambda port: port.send_message("c", "m"),  # type: ignore[attr-defined]
    SurfaceName.CONFIGURATION: lambda port: port.get_config("k"),  # type: ignore[attr-defined]
    SurfaceName.CACHE: lambda port: port.get("k"),  # type: ignore[attr-defined]
    SurfaceName.BLOB: lambda port: port.get_blob("bk", "k"),  # type: ignore[attr-defined]
    SurfaceName.SIEM: lambda port: port.send_event("i", {}),  # type: ignore[attr-defined]
}


@pytest.mark.parametrize("surface", SurfaceName)
async def test_every_adapter_gets_the_configured_timeout(surface: SurfaceName) -> None:
    http, smtp, redis = InMemoryHttpServer(), InMemorySmtpServer(), InMemoryRedis()
    factory = DirectSurfaceFactory(
        _config(surfaces=SurfacesConfig(adapter_timeout_seconds=7)),
        opener=http,
        smtp=smtp,
        redis_connect=redis.connector(),
    )

    # Nothing is routed: the call fails after the double has recorded the bound it was given.
    with contextlib.suppress(Exception):
        await CALLS[surface](factory.build(surface))

    seen = [r.timeout for r in http.requests] + smtp.timeouts + [t for *_, t in redis.dialled]
    assert seen
    assert set(seen) == {7}


@pytest.mark.parametrize("surface", SurfaceName)
def test_build_and_get_agree_for_every_surface_name(surface: SurfaceName) -> None:
    factory = DirectSurfaceFactory(_config())

    surfaces = factory.all()

    assert type(surfaces.get(surface)) is type(factory.build(surface))
    assert surfaces.get(surface) is getattr(surfaces, surface.config_table)


def test_factory_satisfies_its_interface() -> None:
    factory: DirectSurfaceFactoryInterface = DirectSurfaceFactory(None)

    assert isinstance(factory, DirectSurfaceFactoryInterface)
