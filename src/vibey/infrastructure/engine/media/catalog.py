# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The providers a project may use: the sovereign default, then what it declares."""

from collections.abc import Callable

from vibey.application.engine.interfaces.media import MediaProvider
from vibey.domain.engine.config import MediaConfig
from vibey.infrastructure.engine.media.http_provider import HttpMediaProvider
from vibey.infrastructure.engine.media.interfaces.media_interfaces import MediaTransportInterface
from vibey.infrastructure.engine.media.moderation import ArtifactInspector
from vibey.infrastructure.engine.media.placeholder import PlaceholderMediaProvider


class ConfiguredMediaCatalog:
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

    def providers_for(self, config: MediaConfig) -> tuple[MediaProvider, ...]:
        declared: list[MediaProvider] = [
            HttpMediaProvider(
                provider,
                transport=self._transport,
                environ=self._environ,
                inspector=self._inspector,
            )
            for provider in config.providers.values()
        ]
        return (PlaceholderMediaProvider(inspector=self._inspector), *declared)
