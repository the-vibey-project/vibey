# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Templates` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.unprocessable_reason import UnprocessableReason


@runtime_checkable
class TemplatesInterface(Protocol):
    @staticmethod
    def build_failure_alert_body(
        *,
        attachment_name: str,
        correlation_id: str,
        sender: str,
        error_summary: str,
        audience: str,
        product_name: str = ...,
        sender_send_failed: bool = ...,
        action_steps: tuple[str, ...] | None = ...,
        **extra_context: Any,
    ) -> str:
        """Build an HTML body for a pipeline-failure notification."""
        ...

    @staticmethod
    def build_validation_notice_body(
        *,
        attachment_name: str,
        correlation_id: str,
        sender: str,
        issues: list[Any],
        audience: str,
        product_name: str = ...,
        sender_send_failed: bool = ...,
        **extra_context: Any,
    ) -> str:
        """Soft-fail observation body. Report generated; these are advisory."""
        ...

    @staticmethod
    def build_unprocessable_notification(
        *,
        failure_reason: UnprocessableReason,
        sender: str,
        attachment_summary: list[dict[str, Any]],
        correlation_id: str,
        product_name: str = ...,
        email_subject: str | None = ...,
        email_id: str | None = ...,
    ) -> tuple[str, str, str, str]:
        """Returns ``(sender_subject, sender_body, dev_subject, dev_body)``."""
        ...
