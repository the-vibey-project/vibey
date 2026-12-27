# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The providers a project may use: the sovereign default, then what it declares."""

from collections.abc import Callable

from vibey.application.engine.services.interfaces.media_provider_interface import (
    MediaProviderInterface,
)
from vibey.domain.engine.services.media_config import MediaConfig
from vibey.infrastructure.engine.services.artifact_inspector import ArtifactInspector
from vibey.infrastructure.engine.services.http_media_provider import HttpMediaProvider
from vibey.infrastructure.engine.services.interfaces.configured_media_catalog_interface import (
    ConfiguredMediaCatalogInterface,
)
from vibey.infrastructure.engine.services.interfaces.media_transport_interface import (
    MediaTransportInterface,
)
from vibey.infrastructure.engine.services.placeholder_media_provider import PlaceholderMediaProvider


class ConfiguredMediaCatalog(ConfiguredMediaCatalogInterface):
    """Declared by ``application/interfaces/media.py::MediaProviderCatalog``.

    The placeholder is always first and is not conditional on anything in the config:
    a project with no ``[media]`` table still has a provider. Construction contacts
    nothing; liveness is asked per selection, so a provider that comes back is used again
    and one that goes away is skipped, with no restart.
    """

    def __init__(
        self,
        *,
        transport: MediaTransportInterface,
        environ: Callable[[str], str | None],
        inspector: ArtifactInspector | None = None,
    ) -> None:
        self._transport = transport
        self._environ = environ
        self._inspector = inspector or ArtifactInspector()

    def providers_for(self, config: MediaConfig) -> tuple[MediaProviderInterface, ...]:
        declared: list[MediaProviderInterface] = [
            HttpMediaProvider(
                provider,
                transport=self._transport,
                environ=self._environ,
                inspector=self._inspector,
            )
            for provider in config.providers.values()
        ]
        return (PlaceholderMediaProvider(inspector=self._inspector), *declared)
