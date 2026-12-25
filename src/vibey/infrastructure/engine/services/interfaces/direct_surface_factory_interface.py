# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Builds each surface's direct adapter."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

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
    from vibey.infrastructure.engine.services.interfaces.direct_surfaces_interface import (
        DirectSurfacesInterface,
    )


@runtime_checkable
class DirectSurfaceFactoryInterface(Protocol):
    """A surface that is fully configured gets its sovereign adapter, else its in-memory twin."""

    def tracker(self) -> IssueTrackerPortInterface: ...

    def docs(self) -> DocsPortInterface: ...

    def secrets(self) -> SecretsPortInterface: ...

    def files(self) -> FilesPortInterface: ...

    def email(self) -> EmailPortInterface: ...

    def sms(self) -> SmsPortInterface: ...

    def messaging(self) -> MessagingPortInterface: ...

    def config_store(self) -> ConfigStorePortInterface: ...

    def cache(self) -> CachePortInterface: ...

    def blob(self) -> BlobPortInterface: ...

    def siem(self) -> SiemPortInterface: ...

    def build(self, surface: SurfaceName) -> object:
        """The port for ``surface``, built now."""
        ...

    def all(self) -> DirectSurfacesInterface:
        """Every surface's port."""
        ...

    def backend_name(self, surface: SurfaceName) -> str:
        """The class name of what ``surface`` builds."""
        ...

    def is_real(self, surface: SurfaceName) -> bool:
        """Whether ``surface`` reaches a real backend rather than memory."""
        ...
