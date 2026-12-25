# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Each surface's direct adapter, chosen from the configuration (draft ADR-0047 §2).

A surface that is fully configured gets its sovereign adapter; any other gets its in-memory
twin. The bus is not here: it has no lane, and `build_app` chooses it.
"""

from __future__ import annotations

import urllib.request
from typing import TYPE_CHECKING, cast

from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.repositories.in_memory_cache import InMemoryCache
from vibey.infrastructure.engine.repositories.in_memory_config_store import InMemoryConfigStore
from vibey.infrastructure.engine.services.book_stack_docs_adapter import BookStackDocsAdapter
from vibey.infrastructure.engine.services.direct_surfaces import DirectSurfaces
from vibey.infrastructure.engine.services.forward_email_adapter import ForwardEmailAdapter
from vibey.infrastructure.engine.services.garage_blob_adapter import GarageBlobAdapter
from vibey.infrastructure.engine.services.in_memory_blob import InMemoryBlob
from vibey.infrastructure.engine.services.in_memory_docs import InMemoryDocs
from vibey.infrastructure.engine.services.in_memory_email import InMemoryEmail
from vibey.infrastructure.engine.services.in_memory_files import InMemoryFiles
from vibey.infrastructure.engine.services.in_memory_messaging import InMemoryMessaging
from vibey.infrastructure.engine.services.in_memory_secrets import InMemorySecrets
from vibey.infrastructure.engine.services.in_memory_siem import InMemorySiem
from vibey.infrastructure.engine.services.in_memory_sms import InMemorySms
from vibey.infrastructure.engine.services.in_memory_tracker import InMemoryTracker
from vibey.infrastructure.engine.services.infisical_config_store_adapter import (
    InfisicalConfigStoreAdapter,
)
from vibey.infrastructure.engine.services.interfaces.direct_surface_factory_interface import (
    DirectSurfaceFactoryInterface,
)
from vibey.infrastructure.engine.services.kannel_sms_adapter import KannelSmsAdapter
from vibey.infrastructure.engine.services.matrix_messaging_adapter import MatrixMessagingAdapter
from vibey.infrastructure.engine.services.nextcloud_files_adapter import NextcloudFilesAdapter
from vibey.infrastructure.engine.services.open_bao_secrets_adapter import OpenBaoSecretsAdapter
from vibey.infrastructure.engine.services.plane_tracker_adapter import PlaneTrackerAdapter
from vibey.infrastructure.engine.services.redis_cache_adapter import RedisCacheAdapter
from vibey.infrastructure.engine.services.wazuh_siem_adapter import WazuhSiemAdapter

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.blob_port_interface import (
        BlobPortInterface,
    )
    from vibey.application.engine.services.interfaces.cache_port_interface import (
        CachePortInterface,
    )
    from vibey.application.engine.services.interfaces.config_store_port_interface import (
        ConfigStorePortInterface,
    )
    from vibey.application.engine.services.interfaces.docs_port_interface import (
        DocsPortInterface,
    )
    from vibey.application.engine.services.interfaces.email_port_interface import (
        EmailPortInterface,
    )
    from vibey.application.engine.services.interfaces.files_port_interface import (
        FilesPortInterface,
    )
    from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
        IssueTrackerPortInterface,
    )
    from vibey.application.engine.services.interfaces.messaging_port_interface import (
        MessagingPortInterface,
    )
    from vibey.application.engine.services.interfaces.secrets_port_interface import (
        SecretsPortInterface,
    )
    from vibey.application.engine.services.interfaces.siem_port_interface import (
        SiemPortInterface,
    )
    from vibey.application.engine.services.interfaces.sms_port_interface import (
        SmsPortInterface,
    )
    from vibey.domain.engine.models.surface_name import SurfaceName
    from vibey.domain.engine.models.vibey_config import VibeyConfig
    from vibey.infrastructure.engine.services.interfaces.smtp_connector_interface import (
        SmtpConnectorInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.socket_connector_interface import (
        SocketConnectorInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
        UrlOpenerInterface,
    )


class DirectSurfaceFactory(DirectSurfaceFactoryInterface):
    def __init__(
        self,
        config: VibeyConfig | None,
        *,
        opener: UrlOpenerInterface = urllib.request.urlopen,
        smtp: SmtpConnectorInterface | None = None,
        redis_connect: SocketConnectorInterface | None = None,
    ) -> None:
        self._config = config
        self._opener = opener
        self._smtp = smtp
        self._redis_connect = redis_connect
        self._timeout = (
            config.surfaces.adapter_timeout_seconds
            if config is not None
            else Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS
        )

    def tracker(self) -> IssueTrackerPortInterface:
        if (
            self._config
            and self._config.tracker.url
            and self._config.tracker.token
            and self._config.tracker.workspace_slug
            and self._config.tracker.project_id
        ):
            return PlaneTrackerAdapter(
                timeout=self._timeout,
                opener=self._opener,
                url=self._config.tracker.url,
                token=self._config.tracker.token,
                workspace_slug=self._config.tracker.workspace_slug,
                project_id=self._config.tracker.project_id,
            )
        return InMemoryTracker()

    def docs(self) -> DocsPortInterface:
        if (
            self._config
            and self._config.docs.url
            and self._config.docs.token_id
            and self._config.docs.token_secret
        ):
            return BookStackDocsAdapter(
                timeout=self._timeout,
                opener=self._opener,
                url=self._config.docs.url,
                token_id=self._config.docs.token_id,
                token_secret=self._config.docs.token_secret,
                book_id=self._config.docs.book_id or 1,
            )
        return InMemoryDocs()

    def secrets(self) -> SecretsPortInterface:
        if self._config and self._config.secrets.url and self._config.secrets.token:
            return OpenBaoSecretsAdapter(
                timeout=self._timeout,
                opener=self._opener,
                url=self._config.secrets.url,
                token=self._config.secrets.token,
            )
        return InMemorySecrets()

    def files(self) -> FilesPortInterface:
        if (
            self._config
            and self._config.files.url
            and self._config.files.user
            and self._config.files.password
        ):
            return NextcloudFilesAdapter(
                timeout=self._timeout,
                opener=self._opener,
                url=self._config.files.url,
                user=self._config.files.user,
                password=self._config.files.password,
            )
        return InMemoryFiles()

    def email(self) -> EmailPortInterface:
        if self._config and self._config.email.smtp_host and self._config.email.smtp_port:
            return ForwardEmailAdapter(
                timeout=self._timeout,
                connector=self._smtp,
                smtp_host=self._config.email.smtp_host,
                smtp_port=self._config.email.smtp_port,
                username=self._config.email.username,
                password=self._config.email.password,
                from_email=self._config.email.from_email,
            )
        return InMemoryEmail()

    def sms(self) -> SmsPortInterface:
        if (
            self._config
            and self._config.sms.url
            and self._config.sms.username
            and self._config.sms.password
        ):
            return KannelSmsAdapter(
                timeout=self._timeout,
                opener=self._opener,
                url=self._config.sms.url,
                username=self._config.sms.username,
                password=self._config.sms.password,
                sender=self._config.sms.sender or "vibey",
            )
        return InMemorySms()

    def messaging(self) -> MessagingPortInterface:
        if self._config and self._config.messaging.url and self._config.messaging.token:
            return MatrixMessagingAdapter(
                timeout=self._timeout,
                opener=self._opener,
                url=self._config.messaging.url,
                token=self._config.messaging.token,
            )
        return InMemoryMessaging()

    def config_store(self) -> ConfigStorePortInterface:
        if (
            self._config
            and self._config.config_store.url
            and self._config.config_store.token
            and self._config.config_store.project_id
        ):
            return InfisicalConfigStoreAdapter(
                timeout=self._timeout,
                opener=self._opener,
                url=self._config.config_store.url,
                token=self._config.config_store.token,
                project_id=self._config.config_store.project_id,
                environment=self._config.config_store.environment,
            )
        return InMemoryConfigStore()

    def cache(self) -> CachePortInterface:
        if self._config and self._config.cache.url:
            return RedisCacheAdapter(
                url=self._config.cache.url, timeout=self._timeout, connector=self._redis_connect
            )
        return InMemoryCache()

    def blob(self) -> BlobPortInterface:
        if (
            self._config
            and self._config.blob.url
            and self._config.blob.access_key
            and self._config.blob.secret_key
        ):
            return GarageBlobAdapter(
                timeout=self._timeout,
                opener=self._opener,
                url=self._config.blob.url,
                access_key=self._config.blob.access_key,
                secret_key=self._config.blob.secret_key,
                region=self._config.blob.region,
            )
        return InMemoryBlob()

    def siem(self) -> SiemPortInterface:
        if self._config and self._config.siem.url:
            return WazuhSiemAdapter(
                timeout=self._timeout,
                opener=self._opener,
                url=self._config.siem.url,
                username=self._config.siem.username,
                password=self._config.siem.password,
            )
        return InMemorySiem()

    def build(self, surface: SurfaceName) -> object:
        return cast("object", getattr(self, surface.config_table)())

    def all(self) -> DirectSurfaces:
        return DirectSurfaces(
            tracker=self.tracker(),
            docs=self.docs(),
            secrets=self.secrets(),
            files=self.files(),
            email=self.email(),
            sms=self.sms(),
            messaging=self.messaging(),
            config_store=self.config_store(),
            cache=self.cache(),
            blob=self.blob(),
            siem=self.siem(),
        )

    def backend_name(self, surface: SurfaceName) -> str:
        return type(self.build(surface)).__name__

    def is_real(self, surface: SurfaceName) -> bool:
        return not self.backend_name(surface).startswith("InMemory")
