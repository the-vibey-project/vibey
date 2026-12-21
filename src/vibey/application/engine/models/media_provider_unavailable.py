# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.engine.models.media_provider_error import MediaProviderError


class MediaProviderUnavailable(MediaProviderError):
    """A provider could not be reached or asked for time; the same request may succeed
    later, so the job waits instead of failing."""
