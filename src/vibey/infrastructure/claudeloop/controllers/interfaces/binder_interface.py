# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Binder` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.claudeloop.controllers.interfaces.anthropic_api_gateway_interface import (
        AnthropicApiGatewayInterface,
    )


@runtime_checkable
class BinderInterface(Protocol):
    @staticmethod
    def build_api_click_group(*, gateway: AnthropicApiGatewayInterface | None = ...) -> Any:
        """Build the nested Click group mounted at ``claudeloop api``."""
        ...
