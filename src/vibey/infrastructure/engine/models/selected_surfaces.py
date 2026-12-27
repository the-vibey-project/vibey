# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What the transport choice produced: one port per surface, and the client they share."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.blob_port_interface import (
        BlobPortInterface,
    )
    from vibey.application.engine.services.interfaces.bus_port_interface import (
        BusPortInterface,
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
    from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
        SurfaceLaneClientInterface,
    )


@dataclass(frozen=True, slots=True)
class SelectedSurfaces:
    transport: str
    tracker: IssueTrackerPortInterface
    docs: DocsPortInterface
    secrets: SecretsPortInterface
    files: FilesPortInterface
    email: EmailPortInterface
    sms: SmsPortInterface
    messaging: MessagingPortInterface
    config_store: ConfigStorePortInterface
    cache: CachePortInterface
    bus: BusPortInterface
    blob: BlobPortInterface
    siem: SiemPortInterface
    lane_client: SurfaceLaneClientInterface | None
    """None when the surfaces are reached directly."""
