# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The media-provider port and the seams around it (plan section 14.2).

One vibey-owned protocol, realized by adapters under ``infrastructure/media/``: a
sovereign self-hosted default that is always on, and hosted providers that are
declared-only relays (sub-doctrine 8.b). Interfaces declare; they never consume.
"""

from __future__ import annotations


class MediaProviderError(RuntimeError):
    """A provider refused or failed a request in a way a retry will not change."""
