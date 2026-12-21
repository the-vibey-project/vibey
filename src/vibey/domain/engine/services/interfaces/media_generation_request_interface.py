# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MediaGenerationRequest` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class MediaGenerationRequestInterface(Protocol):
    @property
    def prompt_digest(self) -> str: ...

    def provider_key(self, *, revision: int, provider_id: str) -> str:
        """What a provider may de-duplicate a repeated submission on."""
        ...
