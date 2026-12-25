# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One key chooses queued or direct surfaces, loudly and with no fallback (draft ADR-0047 §2)."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from vibey.domain.engine.models.surface_transport_not_configured import (
    SurfaceTransportNotConfigured,
)
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.infrastructure.engine.models.selected_surfaces import SelectedSurfaces
from vibey.infrastructure.engine.services.interfaces.surface_transport_selector_interface import (
    SurfaceTransportSelectorInterface,
)
from vibey.infrastructure.engine.services.queued_blob import QueuedBlob
from vibey.infrastructure.engine.services.queued_cache import QueuedCache
from vibey.infrastructure.engine.services.queued_config_store import QueuedConfigStore
from vibey.infrastructure.engine.services.queued_docs import QueuedDocs
from vibey.infrastructure.engine.services.queued_email import QueuedEmail
from vibey.infrastructure.engine.services.queued_files import QueuedFiles
from vibey.infrastructure.engine.services.queued_messaging import QueuedMessaging
from vibey.infrastructure.engine.services.queued_secrets import QueuedSecrets
from vibey.infrastructure.engine.services.queued_siem import QueuedSiem
from vibey.infrastructure.engine.services.queued_sms import QueuedSms
from vibey.infrastructure.engine.services.queued_tracker import QueuedTracker

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.bus_port_interface import (
        BusPortInterface,
    )
    from vibey.application.engine.services.interfaces.logger_interface import (
        LoggerInterface,
    )
    from vibey.domain.engine.models.surfaces_config import (
        SurfacesConfig,
    )
    from vibey.domain.engine.services.interfaces.surface_catalogue_interface import (
        SurfaceCatalogueInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.direct_surface_factory_interface import (
        DirectSurfaceFactoryInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
        SurfaceLaneClientInterface,
    )


class SurfaceTransportSelector(SurfaceTransportSelectorInterface):
    """`direct` or `queue`, from one setting for every surface.

    There is no per-surface override and no fallback: `queue` without an AMQP URL fails. The
    bus has no lane, so whichever bus the caller chose is used in both transports."""

    def __init__(
        self,
        *,
        settings: SurfacesConfig,
        direct: DirectSurfaceFactoryInterface,
        bus: BusPortInterface,
        amqp_url: str | None,
        lane_client: Callable[[], SurfaceLaneClientInterface],
        logger: LoggerInterface,
        default_transport: str = Config.DEFAULT_SURFACE_TRANSPORT,
        catalogue: SurfaceCatalogueInterface | None = None,
    ) -> None:
        self._settings = settings
        self._direct = direct
        self._bus = bus
        self._amqp_url = amqp_url
        self._lane_client = lane_client
        self._logger = logger
        self._default_transport = default_transport
        self._catalogue = catalogue or SurfaceCatalogue()

    def select(self) -> SelectedSurfaces:
        transport = self._settings.transport
        if transport == "direct":
            return self._in_process()
        if transport == "queue":
            return self._through_lanes()
        raise ValueError(f"unknown surfaces transport: {transport!r}")

    def _in_process(self) -> SelectedSurfaces:
        # Quiet while `direct` is the default; once `queue` is, choosing `direct` is announced.
        if self._default_transport == "queue":
            real = sorted(s.value for s in self._catalogue.surfaces() if self._direct.is_real(s))
            if real:
                self._logger.warning(
                    "surface.transport.direct",
                    surfaces=real,
                    message="sub-doctrine 8.f is not held: these surfaces are reached "
                    "in-process, not through their lanes (VIBEY_SURFACES_TRANSPORT=direct)",
                )
        return SelectedSurfaces(
            transport="direct",
            tracker=self._direct.tracker(),
            docs=self._direct.docs(),
            secrets=self._direct.secrets(),
            files=self._direct.files(),
            email=self._direct.email(),
            sms=self._direct.sms(),
            messaging=self._direct.messaging(),
            config_store=self._direct.config_store(),
            cache=self._direct.cache(),
            bus=self._bus,
            blob=self._direct.blob(),
            siem=self._direct.siem(),
            lane_client=None,
        )

    def _through_lanes(self) -> SelectedSurfaces:
        if self._amqp_url is None or not self._amqp_url.strip():
            raise SurfaceTransportNotConfigured()
        client = self._lane_client()
        self._logger.info(
            "surface.transport.queue",
            surfaces=sorted(s.value for s in self._catalogue.surfaces()),
        )
        return SelectedSurfaces(
            transport="queue",
            tracker=QueuedTracker(client),
            docs=QueuedDocs(client),
            secrets=QueuedSecrets(client),
            files=QueuedFiles(client),
            email=QueuedEmail(client),
            sms=QueuedSms(client),
            messaging=QueuedMessaging(client),
            config_store=QueuedConfigStore(client),
            cache=QueuedCache(client),
            bus=self._bus,
            blob=QueuedBlob(client),
            siem=QueuedSiem(client),
            lane_client=client,
        )
