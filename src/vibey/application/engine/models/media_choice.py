# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.models.no_provider import NoProvider
from vibey.application.engine.services.interfaces.media_provider_interface import (
    MediaProviderInterface,
)


@dataclass(frozen=True, slots=True)
class MediaChoice:
    provider: MediaProviderInterface | None
    missing: NoProvider | None = None
