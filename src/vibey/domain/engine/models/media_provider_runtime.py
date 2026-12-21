# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.media_provider_descriptor import MediaProviderDescriptor


@dataclass(frozen=True, slots=True)
class MediaProviderRuntime:
    descriptor: MediaProviderDescriptor
    circuit_open: bool = False
