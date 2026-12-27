# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WebTools` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.web_tool_policy_interface import (
        WebToolPolicyInterface,
    )
    from vibey.domain.engine.services.interfaces.web_tool_trust_interface import (
        WebToolTrustInterface,
    )


@runtime_checkable
class WebToolsInterface(Protocol):
    @classmethod
    def web_tool_policy(cls) -> WebToolPolicyInterface: ...

    @classmethod
    def web_tool_trust(cls) -> WebToolTrustInterface: ...
