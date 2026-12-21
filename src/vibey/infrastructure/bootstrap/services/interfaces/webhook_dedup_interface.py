# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WebhookDedup` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class WebhookDedupInterface(Protocol):
    def already_seen(self, key: tuple[str, ...]) -> bool: ...

    def reset(self) -> None:
        """Test-only. Refuses unless AZURE_BOOTSTRAP_ALLOW_RESET=1."""
        ...

    @staticmethod
    def verify_webhook_client_state(
        received_client_state: str | None, *, env_var: str = ...
    ) -> bool:
        """Constant-time comparison of received clientState against the configured value."""
        ...

    @staticmethod
    def validation_token_handshake(validation_token: str | None) -> str | None:
        """Graph subscription-validation handshake — echo the token, or None."""
        ...

    @staticmethod
    def install_graph_webhook_route(
        app: Any,
        path: str,
        *,
        background_handler: Callable[[str], None],
        rate_limit_bucket: Any | None = ...,
        dedup: WebhookDedupInterface | None = ...,
        counter_namespace: str = ...,
    ) -> None:
        """Register a Graph-flavored webhook route on the FastAPI app."""
        ...
