# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HubLandingPage` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class HubLandingPageInterface(Protocol):
    def render(self) -> str: ...

    def content_security_policy(self) -> str: ...

    @classmethod
    def hub_landing_page(cls) -> HubLandingPageInterface: ...
