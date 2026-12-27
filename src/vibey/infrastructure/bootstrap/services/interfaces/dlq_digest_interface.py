# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DlqDigest` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.services.interfaces.email_repo_protocol_interface import (
        EmailRepoProtocolInterface,
    )


@runtime_checkable
class DlqDigestInterface(Protocol):
    @staticmethod
    def issue_resubmit_token(secret: str, *, ttl_seconds: int = ...) -> str: ...

    @staticmethod
    def verify_resubmit_token(secret: str, token: str) -> None: ...

    @staticmethod
    def build_dlq_digest_body(entries: list[dict[str, Any]], resubmit_url: str | None) -> str:
        """5-column escaped HTML table: attachment, sender, dlq_time, reason, detail."""
        ...

    @staticmethod
    def run_dlq_digest(
        service_bus_repo: Any,
        email_repo: EmailRepoProtocolInterface,
        *,
        dev_recipients: Iterable[str],
        api_key: str,
        public_base_url: str,
        max_peek: int = ...,
        subject_prefix: str = ...,
    ) -> dict[str, Any]:
        """Daily DLQ digest + pending-alerts summary email."""
        ...
