# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.media_manifest_entry import MediaManifestEntry
from vibey.domain.engine.models.surface_action import SurfaceAction


@dataclass(frozen=True, slots=True)
class ScreenSurface:
    screen_id: str
    name: str
    action: SurfaceAction
    responsive_states: tuple[str, ...]
    accessibility_requirements: tuple[str, ...]
    media_manifest: tuple[MediaManifestEntry, ...]
