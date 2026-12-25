# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The direct adapter of every surface that has a lane."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from vibey.infrastructure.engine.services.interfaces.direct_surfaces_interface import (
    DirectSurfacesInterface,
)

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


@dataclass(frozen=True, slots=True)
class DirectSurfaces(DirectSurfacesInterface):
    tracker: IssueTrackerPortInterface
    docs: DocsPortInterface
    secrets: SecretsPortInterface
    files: FilesPortInterface
    email: EmailPortInterface
    sms: SmsPortInterface
    messaging: MessagingPortInterface
    config_store: ConfigStorePortInterface
    cache: CachePortInterface
    blob: BlobPortInterface
    siem: SiemPortInterface

    def get(self, surface: SurfaceName) -> object:
        return cast("object", getattr(self, surface.config_table))
