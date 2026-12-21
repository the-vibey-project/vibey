# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.media_candidate import MediaCandidate


@dataclass(frozen=True, slots=True)
class MediaSelection:
    provider_id: str
    candidates: tuple[MediaCandidate, ...]  # updated SWRR state
